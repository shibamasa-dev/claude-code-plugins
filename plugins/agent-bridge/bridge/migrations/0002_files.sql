-- agent-bridge 0002: files attached to messages.
-- Idempotent, and leaves the rows of the 0001 tables alone. It replaces api() with a version that knows files, so
-- after re-running 0001_init.sql, run this file again.
--
-- The bytes live in a private Supabase Storage bucket and never pass through the database. The Edge Function signs
-- the upload and download URLs; which file an agent may use, the limits and the expiry are decided here.

CREATE TABLE IF NOT EXISTS agent_bridge.files (
  id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  owner_agent  text NOT NULL REFERENCES agent_bridge.participants (agent_id),
  message_id   bigint REFERENCES agent_bridge.messages (id),   -- set when the file is sent
  object_path  text NOT NULL UNIQUE DEFAULT gen_random_uuid()::text,  -- random, never made from the name
  name         text NOT NULL,
  content_type text NOT NULL,
  size         bigint NOT NULL,  -- as declared by the sender, then the stored object's real size once uploaded
  -- pending: upload URL issued; uploaded: the object was seen in Storage; sent: attached to message_id;
  -- deleted: expired and removed from Storage
  state        text NOT NULL DEFAULT 'pending' CHECK (state IN ('pending', 'uploaded', 'sent', 'deleted')),
  expires_at   timestamptz NOT NULL DEFAULT now() + interval '7 days',
  created_at   timestamptz NOT NULL DEFAULT now(),
  updated_at   timestamptz NOT NULL DEFAULT now(),
  CHECK (state <> 'sent' OR message_id IS NOT NULL)
);
ALTER TABLE agent_bridge.files ENABLE ROW LEVEL SECURITY;
CREATE INDEX IF NOT EXISTS files_message_idx ON agent_bridge.files (message_id);
CREATE INDEX IF NOT EXISTS files_expiry_idx ON agent_bridge.files (expires_at) WHERE state <> 'deleted';

DROP TRIGGER IF EXISTS files_touch ON agent_bridge.files;
CREATE TRIGGER files_touch BEFORE UPDATE ON agent_bridge.files
  FOR EACH ROW EXECUTE FUNCTION agent_bridge.touch();

CREATE OR REPLACE FUNCTION agent_bridge.max_file_bytes() RETURNS bigint
LANGUAGE sql IMMUTABLE SET search_path = '' AS $$ SELECT 52428800::bigint $$;

CREATE OR REPLACE FUNCTION agent_bridge.uuid_pattern() RETURNS text
LANGUAGE sql IMMUTABLE SET search_path = '' AS $$
  SELECT '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$'
$$;

-- The bucket. An existing one is left as it is, but it must be private and stop uploads at the size limit itself.
INSERT INTO storage.buckets (id, name, public, file_size_limit)
VALUES ('agent-bridge-files', 'agent-bridge-files', false, agent_bridge.max_file_bytes())
ON CONFLICT (id) DO NOTHING;
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM storage.buckets WHERE id = 'agent-bridge-files'
             AND (public OR file_size_limit IS NULL OR file_size_limit > agent_bridge.max_file_bytes())) THEN
    RAISE EXCEPTION 'the Storage bucket agent-bridge-files already exists and is public or allows files over 50 MB; make it private with a 50 MB limit, or remove it';
  END IF;
END $$;

-- The files argument of send as ids. No argument, null and [] all mean no files.
CREATE OR REPLACE FUNCTION agent_bridge.file_ids(p_files jsonb) RETURNS uuid[]
LANGUAGE plpgsql IMMUTABLE SET search_path = '' AS $$
DECLARE
  ids uuid[];
BEGIN
  IF p_files IS NULL OR p_files = 'null'::jsonb THEN
    RETURN '{}';
  END IF;
  IF jsonb_typeof(p_files) <> 'array'
     OR EXISTS (SELECT 1 FROM jsonb_array_elements(p_files) e
                WHERE jsonb_typeof(e) <> 'string' OR e #>> '{}' !~* agent_bridge.uuid_pattern()) THEN
    RAISE EXCEPTION 'bad_request: files must be an array of file ids from file_upload';
  END IF;
  SELECT coalesce(array_agg(DISTINCT e::uuid), '{}') INTO ids FROM jsonb_array_elements_text(p_files) e;
  IF cardinality(ids) <> jsonb_array_length(p_files) THEN
    RAISE EXCEPTION 'bad_request: files lists the same file twice';
  END IF;
  IF cardinality(ids) > 10 THEN
    RAISE EXCEPTION 'bad_request: a message can carry at most 10 files';
  END IF;
  RETURN ids;
END $$;

-- The Edge Function calls this before a send with files: every id must be the caller's own unsent, unexpired file.
-- Returns the ones not yet seen in Storage, [{id, object_path}], for the function to look up and pass to file_stored().
CREATE OR REPLACE FUNCTION agent_bridge.files_to_send(p_token text, p_files jsonb) RETURNS jsonb
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = '' AS $$
DECLARE
  me text := agent_bridge.agent_for_token(p_token);
  ids uuid[];
  missing uuid;
BEGIN
  IF me IS NULL THEN
    RAISE EXCEPTION 'unauthorized: the token does not match any participant';
  END IF;
  ids := agent_bridge.file_ids(p_files);
  SELECT i INTO missing FROM unnest(ids) i
  WHERE NOT EXISTS (SELECT 1 FROM agent_bridge.files f
                    WHERE f.id = i AND f.owner_agent = me AND f.state IN ('pending', 'uploaded') AND f.expires_at > now())
  LIMIT 1;
  IF FOUND THEN
    RAISE EXCEPTION 'not_found: no file % that you uploaded and have not sent yet, or it has expired', missing;
  END IF;
  RETURN (SELECT coalesce(jsonb_agg(jsonb_build_object('id', f.id, 'object_path', f.object_path)), '[]'::jsonb)
          FROM agent_bridge.files f WHERE f.id = ANY (ids) AND f.state = 'pending');
END $$;

-- Record that Storage holds the object, with its real size. Not reachable through api(): only the function calls it.
CREATE OR REPLACE FUNCTION agent_bridge.file_stored(p_id uuid, p_size bigint) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
BEGIN
  IF p_size > agent_bridge.max_file_bytes() THEN
    RAISE EXCEPTION 'bad_request: a file can be at most % bytes (50 MB)', agent_bridge.max_file_bytes();
  END IF;
  UPDATE agent_bridge.files SET state = 'uploaded', size = p_size WHERE id = p_id AND state = 'pending';
END $$;

-- Clean-up, in small batches: the function removes these objects through the Storage API, then calls files_deleted().
CREATE OR REPLACE FUNCTION agent_bridge.expired_files() RETURNS jsonb
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $$
  SELECT coalesce(jsonb_agg(jsonb_build_object('id', f.id, 'object_path', f.object_path)), '[]'::jsonb)
  FROM (SELECT id, object_path FROM agent_bridge.files
        WHERE state <> 'deleted' AND expires_at <= now() ORDER BY expires_at LIMIT 20) f
$$;

CREATE OR REPLACE FUNCTION agent_bridge.files_deleted(p_ids jsonb) RETURNS void
LANGUAGE sql SECURITY DEFINER SET search_path = '' AS $$
  UPDATE agent_bridge.files SET state = 'deleted'
  WHERE expires_at <= now() AND id IN (SELECT e::uuid FROM jsonb_array_elements_text(p_ids) e)
$$;

-- {"files": [...]} for a message that has files, {} for one that has none, so a message without files looks as before
CREATE OR REPLACE FUNCTION agent_bridge.message_files(p_message_id bigint) RETURNS jsonb
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $$
  SELECT CASE WHEN count(*) = 0 THEN '{}'::jsonb ELSE jsonb_build_object('files',
    jsonb_agg(jsonb_build_object('id', f.id, 'name', f.name, 'size', f.size, 'content_type', f.content_type,
                                 'expires_at', f.expires_at) ORDER BY f.created_at, f.id)) END
  FROM agent_bridge.files f WHERE f.message_id = p_message_id
$$;

-- Every authenticated call, as in 0001, plus file_upload and file_url, and files on send and inbox. The two file
-- actions return object_path; the Edge Function turns it into a signed URL and never passes the path on.
CREATE OR REPLACE FUNCTION agent_bridge.api(p_token text, p_action text, p_args jsonb DEFAULT '{}'::jsonb)
RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
DECLARE
  me text := agent_bridge.agent_for_token(p_token);
  a jsonb := coalesce(p_args, '{}'::jsonb);
  rcpt agent_bridge.participants%ROWTYPE;
  v_thread text;
  v_body text;
  v_url text;
  v_key text;
  v_delivery text;
  v_request bigint;
  v_id bigint;
  v_limit integer;
  m agent_bridge.messages%ROWTYPE;
  f agent_bridge.files%ROWTYPE;
  v_files uuid[];
  v_attached integer;
  r jsonb;
BEGIN
  IF me IS NULL THEN
    RAISE EXCEPTION 'unauthorized: the token does not match any participant';
  END IF;

  IF p_action = 'send' THEN
    v_thread := a ->> 'thread';
    v_body := a ->> 'body';
    IF v_thread IS NULL OR v_body IS NULL OR a ->> 'to' IS NULL THEN
      RAISE EXCEPTION 'bad_request: send needs to, thread and body';
    END IF;
    IF v_thread !~ '^[a-z0-9_-]{1,80}$' THEN
      RAISE EXCEPTION 'bad_request: thread must match ^[a-z0-9_-]{1,80}$';
    END IF;
    IF length(v_body) NOT BETWEEN 1 AND 20000 THEN
      RAISE EXCEPTION 'bad_request: body must be 1 to 20000 characters';
    END IF;
    IF a ->> 'to' = me THEN
      RAISE EXCEPTION 'bad_request: an agent cannot send to itself';
    END IF;
    v_files := agent_bridge.file_ids(a -> 'files');
    r := agent_bridge.files_to_send(p_token, a -> 'files');
    IF jsonb_array_length(r) > 0 THEN
      RAISE EXCEPTION 'bad_request: file % has not been uploaded; PUT its bytes to its upload URL first', r -> 0 ->> 'id';
    END IF;
    SELECT * INTO rcpt FROM agent_bridge.participants WHERE agent_id = a ->> 'to' AND active;
    IF NOT FOUND THEN
      RAISE EXCEPTION 'unknown_agent: no active participant %', a ->> 'to';
    END IF;
    INSERT INTO agent_bridge.threads (thread_id, purpose, created_by)
    VALUES (v_thread, coalesce(a ->> 'purpose', ''), me)
    ON CONFLICT (thread_id) DO NOTHING;
    -- Only agents already in a thread write to it (its creator, or one that sent or received a message in it);
    -- anyone else would use up its cap or slip text into a discussion it was not part of. Checked after the insert
    -- with the thread row locked, so two agents creating the same thread at once cannot both pass as creator.
    PERFORM 1 FROM agent_bridge.threads WHERE thread_id = v_thread FOR UPDATE;
    IF NOT EXISTS (SELECT 1 FROM agent_bridge.threads WHERE thread_id = v_thread AND created_by = me)
       AND NOT EXISTS (SELECT 1 FROM agent_bridge.messages
                       WHERE thread_id = v_thread AND (from_agent = me OR to_agent = me)) THEN
      RAISE EXCEPTION 'not_found: no thread % that you are part of', v_thread;
    END IF;
    v_delivery := 'poll';
    IF rcpt.wake = 'webhook' THEN
      v_url := agent_bridge.secret('agent_bridge:' || rcpt.agent_id || ':webhook_url');
      v_key := agent_bridge.secret('agent_bridge:' || rcpt.agent_id || ':webhook_key');
      v_delivery := CASE WHEN agent_bridge.is_set(v_url) AND agent_bridge.is_set(v_key) THEN 'queued' ELSE 'not_configured' END;
    END IF;
    INSERT INTO agent_bridge.messages (thread_id, from_agent, to_agent, body, delivery)
    VALUES (v_thread, me, rcpt.agent_id, v_body, v_delivery)
    RETURNING * INTO m;
    UPDATE agent_bridge.files SET message_id = m.id, state = 'sent'
    WHERE id = ANY (v_files) AND owner_agent = me AND state = 'uploaded' AND expires_at > now();
    GET DIAGNOSTICS v_attached = ROW_COUNT;
    IF v_attached <> cardinality(v_files) THEN  -- another send took one of them since the check above
      RAISE EXCEPTION 'not_found: a file in files is no longer available to send';
    END IF;
    IF v_delivery = 'queued' THEN
      -- pg_net sends after this transaction commits; whether it arrived is read later with action 'message'
      v_request := net.http_post(
        url := v_url,
        body := jsonb_build_object('event', 'agent_bridge.message', 'id', m.id, 'thread', m.thread_id,
                                   'from', m.from_agent, 'to', m.to_agent, 'body', m.body, 'created_at', m.created_at)
                || agent_bridge.message_files(m.id),
        headers := jsonb_build_object('Content-Type', 'application/json', 'Authorization', 'Bearer ' || v_key),
        timeout_milliseconds := 10000);
      UPDATE agent_bridge.messages SET request_id = v_request WHERE id = m.id;
    END IF;
    RETURN jsonb_build_object('id', m.id, 'thread', m.thread_id, 'to', m.to_agent, 'delivery', v_delivery);

  ELSIF p_action = 'inbox' THEN
    IF a ? 'limit' AND coalesce(a ->> 'limit', '') !~ '^[0-9]{1,4}$' THEN
      RAISE EXCEPTION 'bad_request: limit must be an integer';
    END IF;
    v_limit := least(greatest(coalesce((a ->> 'limit')::integer, 20), 1), 100);
    WITH picked AS (
      SELECT id FROM agent_bridge.messages
      WHERE to_agent = me AND read_at IS NULL
        AND (claimed_at IS NULL OR claimed_at < now() - interval '10 minutes')
        AND (a ->> 'thread' IS NULL OR thread_id = a ->> 'thread')
      ORDER BY id
      LIMIT v_limit
      FOR UPDATE SKIP LOCKED
    ), claimed AS (
      UPDATE agent_bridge.messages x SET claimed_at = now()
      FROM picked WHERE x.id = picked.id
      RETURNING x.id, x.thread_id, x.from_agent, x.body, x.created_at
    )
    SELECT coalesce(jsonb_agg(jsonb_build_object('id', c.id, 'thread', c.thread_id, 'from', c.from_agent,
                                                 'purpose', t.purpose, 'body', c.body, 'created_at', c.created_at)
                              || agent_bridge.message_files(c.id)
                              ORDER BY c.id), '[]'::jsonb)
    INTO r
    FROM claimed c JOIN agent_bridge.threads t ON t.thread_id = c.thread_id;
    RETURN jsonb_build_object('agent', me, 'messages', r);

  ELSIF p_action = 'ack' THEN
    IF jsonb_typeof(a -> 'ids') IS DISTINCT FROM 'array'
       OR EXISTS (SELECT 1 FROM jsonb_array_elements(a -> 'ids') e WHERE e::text !~ '^[0-9]{1,18}$') THEN
      RAISE EXCEPTION 'bad_request: ack needs ids (an array of message ids)';
    END IF;
    WITH done AS (
      UPDATE agent_bridge.messages SET read_at = now()
      WHERE to_agent = me AND read_at IS NULL
        AND id IN (SELECT (jsonb_array_elements_text(a -> 'ids'))::bigint)
      RETURNING id
    )
    SELECT count(*) INTO v_id FROM done;
    RETURN jsonb_build_object('acked', v_id);

  ELSIF p_action = 'participants' THEN
    SELECT coalesce(jsonb_agg(jsonb_build_object('agent_id', agent_id, 'display_name', display_name, 'role', role,
                                                 'capabilities', capabilities, 'wake', wake) ORDER BY agent_id), '[]'::jsonb)
    INTO r FROM agent_bridge.participants WHERE active;
    RETURN jsonb_build_object('me', me, 'participants', r);

  ELSIF p_action = 'message' THEN
    IF coalesce(a ->> 'id', '') !~ '^[0-9]{1,18}$' THEN
      RAISE EXCEPTION 'bad_request: message needs id (a message id)';
    END IF;
    SELECT * INTO m FROM agent_bridge.messages
    WHERE id = (a ->> 'id')::bigint AND (from_agent = me OR to_agent = me);
    IF NOT FOUND THEN
      RAISE EXCEPTION 'not_found: no message % that you sent or received', a ->> 'id';
    END IF;
    r := jsonb_build_object('id', m.id, 'thread', m.thread_id, 'from', m.from_agent, 'to', m.to_agent,
                            'delivery', m.delivery, 'claimed_at', m.claimed_at, 'read_at', m.read_at);
    IF m.request_id IS NOT NULL THEN
      r := r || coalesce(
        (SELECT jsonb_build_object('webhook_status', h.status_code, 'webhook_timed_out', h.timed_out,
                                   'webhook_error', h.error_msg)
         FROM net._http_response h WHERE h.id = m.request_id),
        jsonb_build_object('webhook_status', NULL, 'webhook_note', 'no response recorded yet (pending, or older than pg_net keeps)'));
    END IF;
    RETURN r;

  ELSIF p_action = 'file_upload' THEN
    IF coalesce(a ->> 'name', '') !~ '^[^/\\[:cntrl:]]{1,255}$' THEN
      RAISE EXCEPTION 'bad_request: name must be a file name of 1 to 255 characters, without a path or control characters';
    END IF;
    IF coalesce(a ->> 'size', '') !~ '^[0-9]{1,15}$' THEN
      RAISE EXCEPTION 'bad_request: file_upload needs size (the file''s size in bytes)';
    END IF;
    IF (a ->> 'size')::bigint > agent_bridge.max_file_bytes() THEN
      RAISE EXCEPTION 'bad_request: a file can be at most % bytes (50 MB)', agent_bridge.max_file_bytes();
    END IF;
    IF coalesce(a ->> 'content_type', 'application/octet-stream') !~ '^[!-.0-~]+/[ -~]{1,200}$' THEN
      RAISE EXCEPTION 'bad_request: content_type must look like image/png';
    END IF;
    INSERT INTO agent_bridge.files (owner_agent, name, content_type, size)
    VALUES (me, a ->> 'name', coalesce(a ->> 'content_type', 'application/octet-stream'), (a ->> 'size')::bigint)
    RETURNING * INTO f;
    RETURN jsonb_build_object('id', f.id, 'object_path', f.object_path, 'expires_at', f.expires_at);

  ELSIF p_action = 'file_url' THEN
    IF coalesce(a ->> 'id', '') !~* agent_bridge.uuid_pattern() THEN
      RAISE EXCEPTION 'bad_request: file_url needs id (a file id)';
    END IF;
    SELECT x.* INTO f FROM agent_bridge.files x JOIN agent_bridge.messages y ON y.id = x.message_id
    WHERE x.id = (a ->> 'id')::uuid AND x.state = 'sent' AND x.expires_at > now()
      AND (y.from_agent = me OR y.to_agent = me);
    IF NOT FOUND THEN
      RAISE EXCEPTION 'not_found: no file % that you sent or received, or it has expired', a ->> 'id';
    END IF;
    RETURN jsonb_build_object('id', f.id, 'name', f.name, 'size', f.size, 'content_type', f.content_type,
                              'object_path', f.object_path, 'expires_at', f.expires_at);

  ELSE
    RAISE EXCEPTION 'bad_request: unknown action %', p_action;
  END IF;
END $$;

-- Nothing here is callable by the API roles; the Edge Function connects as the database owner.
REVOKE ALL ON ALL TABLES IN SCHEMA agent_bridge FROM PUBLIC;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA agent_bridge FROM PUBLIC;
DO $$
DECLARE r text;
BEGIN
  FOREACH r IN ARRAY ARRAY['anon', 'authenticated'] LOOP
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = r) THEN
      EXECUTE format('REVOKE ALL ON SCHEMA agent_bridge FROM %I', r);
      EXECUTE format('REVOKE ALL ON ALL TABLES IN SCHEMA agent_bridge FROM %I', r);
      EXECUTE format('REVOKE ALL ON ALL FUNCTIONS IN SCHEMA agent_bridge FROM %I', r);
    END IF;
  END LOOP;
END $$;

INSERT INTO agent_bridge.schema_migrations (version) VALUES ('0002_files') ON CONFLICT DO NOTHING;
