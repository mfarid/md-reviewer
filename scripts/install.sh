#!/bin/sh
# Shipped at the root of the offline bundle.
set -eu
cd "$(dirname "$0")"
shasum -a 256 -c SHA256SUMS
case "$(docker info --format '{{.Architecture}}')" in
  aarch64|arm64) cpu=arm64 ;;
  x86_64|amd64) cpu=amd64 ;;
  *) echo 'Unsupported Docker architecture.' >&2; exit 1 ;;
esac
if ! grep -q "platform: linux/$cpu$" compose.yaml && [ "${ALLOW_EMULATION:-}" != 1 ]; then
  echo "Use the $cpu archive for this Docker host." >&2
  exit 1
fi
docker image load -i review-images.tar
while read -r tag expected; do
  test "$(docker image inspect -f '{{.Id}}' "$tag")" = "$expected" || exit 1
done < images.txt
project=${COMPOSE_PROJECT_NAME:-mdreader}
if [ ! -f .env ] && docker volume inspect "${project}_data" >/dev/null 2>&1; then
  echo 'Existing data volume found. Follow the upgrade instructions in README.md.' >&2
  exit 1
fi
./scripts/init-local.sh
docker compose up --no-build --pull never --wait
echo 'Ready. On first install run docker compose exec app python manage.py create_local_user'
