#!/bin/sh
# Requires built images and an ephemeral loopback port. Operates only on a fresh project.
set -eu
cd "$(dirname "$0")/.."
project=mdreader-smoke-$(openssl rand -hex 8)
stack() { docker compose -p "$project" -f compose.yaml -f compose.check.yaml "$@"; }
cleanup() {
  stack down
  docker volume rm "${project}_data" >/dev/null
}
trap cleanup EXIT
export SMOKE_PASSWORD=$(openssl rand -hex 24)
for phase in write read; do
  stack up --no-build --pull never --wait
  host=$(stack port app 8000)
  case "$host" in 127.0.0.1:*) ;; *) exit 1 ;; esac
  curl --noproxy '*' -fsS "http://$host/ready/"
  [ -z "$(docker port "$(stack ps -q db)")" ]
  [ "$(docker network inspect -f '{{.Internal}}' "${project}_private")" = true ]
  # Leave only the private PostgreSQL network. Use HTTP within app for this leg.
  docker network disconnect "${project}_loopback" "$(stack ps -q app)"
  stack exec -T -e SMOKE_PASSWORD app python - "$phase" < scripts/smoke.py
  if [ "$phase" = write ]; then
    stack down
  fi
done
