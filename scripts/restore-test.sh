#!/bin/sh
# Use only trusted local dumps. The target is a new, disposable PostgreSQL service.
set -eu
dump=${1:?Supply a trusted custom-format database dump}
exec 3< "$dump"
cd "$(dirname "$0")/.."
project=mdreader-drill-$(openssl rand -hex 8)
stack() { docker compose -p "$project" "$@"; }
cleanup() {
  stack down
  docker volume rm "${project}_data" >/dev/null
}
trap cleanup EXIT
stack up --no-build --pull never --wait db
stack exec -T db pg_restore -U bootstrap -d mdreader --exit-on-error --single-transaction <&3
stack run --rm --no-deps --pull never -T -e MDREADER_LOCAL_USER= --entrypoint python app - < scripts/verify-restore.py
