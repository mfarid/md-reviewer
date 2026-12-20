#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
docker build --target frontend -t mdreader-frontend-tests:local .
tests() { docker compose -f compose.test.yaml "$@"; }
trap 'tests down' EXIT
tests build
tests run --rm tests
if [ "${1:-}" = --release ]; then
  ./scripts/init-local.sh
  docker compose build app
  docker build -t mdreader-browser:local -f web/tests/Dockerfile .
  ./scripts/smoke.sh
  ./scripts/upgrade-check.sh
  ./scripts/package.sh
  version=$(awk '$1=="image:" && $2 ~ /^mdreader:/ {split($2, tag, ":"); print tag[2]}' compose.yaml)
  for cpu in arm64 amd64; do
    ./scripts/check-package.sh "mdreader-$version-$cpu.tar.gz"
  done
fi
