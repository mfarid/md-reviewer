#!/bin/sh
# Source release rehearsal. Only the disposable projects use these overrides.
set -eu
cd "$(dirname "$0")/.."
old=${1:-mdreader:0.4.0}
docker image inspect "$old" >/dev/null
umask 077
stage=$(mktemp -d)
export AUDIT_PATH="$PWD/scripts/check"
export SMOKE_PASSWORD=$(openssl rand -hex 24)
test_project=mdreader-upgrade-$(openssl rand -hex 8)
previous() {
  docker compose -p "$project" -f compose.yaml -f compose.offline-test.yaml -f "$stage/previous.yaml" "$@"
}
current() {
  docker compose -p "$project" -f compose.yaml -f compose.offline-test.yaml "$@"
}
cleanup() {
  for project in "$test_project" "$test_project-rollback"; do
    current down -v
  done
  rm -rf "$stage"
}
printf 'services:\n  app:\n    image: %s\n' "$old" > "$stage/previous.yaml"
trap cleanup EXIT
project=$test_project
previous up --no-build --pull never --wait
previous exec -T -e SMOKE_PASSWORD app python - write < scripts/smoke.py
previous stop app
previous exec -T db pg_dump -U bootstrap -Fc mdreader > "$stage/pre-upgrade.dump"
current up --no-build --pull never --wait
current exec -T -e SMOKE_PASSWORD app python - read < scripts/smoke.py
echo 'PASS upgrade in place'
project=$test_project-rollback
previous up --no-build --pull never --wait db
previous exec -T db pg_restore -U bootstrap -d mdreader --single-transaction --exit-on-error < "$stage/pre-upgrade.dump"
previous up --no-build --pull never --wait
previous exec -T -e SMOKE_PASSWORD app python - read < scripts/smoke.py
echo 'PASS rollback from pre-upgrade dump on a separate volume'
