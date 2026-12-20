#!/bin/sh
# Exercise a locally built, trusted archive on a brand new volume.
set -eu
cd "$(dirname "$0")/.."
root=$PWD
archive=${1:?Supply an archive filename from releases}
shift
cd releases
shasum -a 256 -c "$archive.sha256"
stage=$(mktemp -d "$PWD/.install.XXXXXXXX")
export COMPOSE_PROJECT_NAME=mdreader-check-$(openssl rand -hex 8)
export COMPOSE_FILE="compose.yaml:$root/compose.offline-test.yaml"
export AUDIT_PATH="$root/scripts/check"
cleanup() {
  if [ -f "$stage/${archive%.tar.gz}/.env" ]; then
    docker compose down -v
  fi
  rm -rf "$stage"
}
trap cleanup EXIT
tar -xzf "$archive" -C "$stage"
cd "$stage/${archive%.tar.gz}"
ALLOW_EMULATION=1 ./install.sh
test "$(docker network inspect -f '{{.Internal}}' "${COMPOSE_PROJECT_NAME}_private")" = true
check_isolation() {
  for service in app db; do
    id=$(docker compose ps -q "$service")
    test -z "$(docker port "$id")"
    test "$(docker inspect -f '{{len .NetworkSettings.Networks}}' "$id")" = 1
    test "$(docker inspect -f '{{range .NetworkSettings.Networks}}{{.NetworkID}}{{end}}' "$id")" = \
      "$(docker network inspect -f '{{.Id}}' "${COMPOSE_PROJECT_NAME}_private")"
  done
}
check_isolation
export SMOKE_PASSWORD=$(openssl rand -hex 24)
docker compose exec -T -e SMOKE_PASSWORD app python - write < scripts/smoke.py
docker compose logs --no-color > "$stage/log"
docker compose down
docker compose up --no-build --pull never --wait
check_isolation
docker compose exec -T -e SMOKE_PASSWORD app python - read < scripts/smoke.py
export REVIEW_PASSWORD=$(openssl rand -hex 24)
printf 'pilot\n%s\n%s\n' "$REVIEW_PASSWORD" "$REVIEW_PASSWORD" | docker compose exec -T app python manage.py create_local_user
if [ "$#" -eq 0 ]; then set -- chromium firefox webkit; fi
for engine do
  docker run --rm --pull never --network "container:$(docker compose ps -q app)" --shm-size=1g \
    -e REVIEW_URL=http://127.0.0.1:8000 -e REVIEW_ENGINE="$engine" -e REVIEW_PASSWORD mdreader-browser:local
done
docker compose logs --no-color >> "$stage/log"
if grep -Eq 'CanarySource5|CanaryComment5|UNEXPECTED_NETWORK_ATTEMPT' "$stage/log" ||
   grep -Fq "$REVIEW_PASSWORD" "$stage/log"; then
  echo 'Privacy check failed.' >&2
  exit 1
fi
dump=$(./scripts/backup.sh "$stage")
./scripts/restore-test.sh "$dump"
echo "PASS $archive"
