// agent-bridge Edge Function (Supabase, Deno). Deploy with JWT verification off: it authenticates each caller
// itself with the per-agent token kept in Vault, and the unauthenticated GET returns counts only.
// It connects to the database with SUPABASE_DB_URL, which Supabase provides to every Edge Function,
// one connection per instance, so a busy bridge cannot crowd out the project's other clients.
// File bytes never pass through here: it only signs Storage URLs, with the key Supabase provides to every function.
import postgres from "npm:postgres@3.4.5";
import { createClient } from "npm:@supabase/supabase-js@2.120.0";
import { handle } from "./router.mjs";

const sql = postgres(Deno.env.get("SUPABASE_DB_URL")!, { prepare: false, max: 1, idle_timeout: 20 });

const db = {
  async status(agent: string) {
    const [row] = await sql`SELECT agent_bridge.status(${agent}) AS r`;
    return row.r;
  },
  async api(token: string, action: string, args: Record<string, unknown>) {
    const [row] = await sql`SELECT agent_bridge.api(${token}, ${action}, ${sql.json(args)}) AS r`;
    return row.r;
  },
  async filesToSend(token: string, files: unknown) {
    const [row] = await sql`SELECT agent_bridge.files_to_send(${token}, ${sql.json(files as never)}) AS r`;
    return row.r;
  },
  async fileStored(id: string, size: number) {
    await sql`SELECT agent_bridge.file_stored(${id}, ${size})`;
  },
  async expiredFiles() {
    const [row] = await sql`SELECT agent_bridge.expired_files() AS r`;
    return row.r;
  },
  async filesDeleted(ids: string[]) {
    await sql`SELECT agent_bridge.files_deleted(${sql.json(ids)})`;
  },
};

// The secret key: SUPABASE_SECRET_KEYS is a JSON object of named keys; a project that has only the legacy keys gets
// SUPABASE_SERVICE_ROLE_KEY instead. https://supabase.com/docs/guides/functions/secrets
function storageKey() {
  const keys = JSON.parse(Deno.env.get("SUPABASE_SECRET_KEYS") || "{}");
  return keys.default ?? Object.values(keys)[0] ?? Deno.env.get("SUPABASE_SERVICE_ROLE_KEY");
}
const supabaseUrl = Deno.env.get("SUPABASE_URL")!;
// Set only where SUPABASE_URL is an address inside Docker (a self-hosted or local stack)
const publicUrl = Deno.env.get("SUPABASE_PUBLIC_URL") || supabaseUrl;
// Made on use, so a problem with the key can only fail calls that involve files
const bucket = () =>
  createClient(supabaseUrl, storageKey(), { auth: { persistSession: false, autoRefreshToken: false } }).storage.from("agent-bridge-files");
const DOWNLOAD_URL_SECONDS = 600;

const storage = {
  // Valid for 2 hours (fixed by Storage) and for one upload: the object cannot be overwritten afterwards
  async uploadUrl(path: string) {
    const { data, error } = await bucket().createSignedUploadUrl(path);
    if (error) throw error;
    return data.signedUrl.replace(supabaseUrl, publicUrl);
  },
  async downloadUrl(path: string) {
    const { data, error } = await bucket().createSignedUrl(path, DOWNLOAD_URL_SECONDS);
    if (error) throw error;
    return data.signedUrl.replace(supabaseUrl, publicUrl);
  },
  // The stored object's size in bytes, or null when there is no such object
  async size(path: string) {
    const { data, error } = await bucket().info(path);
    if (error && (error as { statusCode?: string }).statusCode === "404") return null;
    if (error) throw error;
    return data.size;
  },
  async remove(paths: string[]) {
    const { error } = await bucket().remove(paths);
    if (error) throw error;
  },
};

declare const EdgeRuntime: { waitUntil(promise: Promise<unknown>): void };

Deno.serve((req: Request) => handle(req, db, storage, (p: Promise<unknown>) => EdgeRuntime.waitUntil(p)));
