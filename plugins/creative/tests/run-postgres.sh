#!/bin/bash
# Run the same tests against Postgres: a throwaway postgres:16 container, and the server under uv (for psycopg).
# Needs docker, psql and uv.
#
# Usage: bash tests/run-postgres.sh   (CREATIVE_HISTORY_PG_PORT=<port> forces the host port)
set -u
cd "$(dirname "$0")" || exit 1
# An empty host port makes Docker pick a free one as it starts the container, so a busy port can't fail the run
cid=$(docker run --rm -d -e POSTGRES_HOST_AUTH_METHOD=trust -p "127.0.0.1:${CREATIVE_HISTORY_PG_PORT:-}:5432" postgres:16) || exit 1
trap 'docker stop "$cid" >/dev/null' EXIT
addr=$(docker port "$cid" 5432/tcp) || exit 1
port=${addr##*:}
export CREATIVE_HISTORY_PG_ADMIN_URL="postgresql://postgres@127.0.0.1:$port/postgres"
for _ in $(seq 60); do psql "$CREATIVE_HISTORY_PG_ADMIN_URL" -X -q -c 'SELECT 1' >/dev/null 2>&1 && break; sleep 1; done
export CREATIVE_HISTORY_SERVER_CMD="uv run --quiet --script"
bash run-all.sh pg-file-only.sh
