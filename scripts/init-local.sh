#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
umask 077
if [ -e .env ]; then
  echo "Keeping existing .env"
  exit 0
fi
temp=$(mktemp .env.XXXXXX)
trap 'rm -f "$temp"' EXIT
for key in DJANGO_SECRET_KEY POSTGRES_PASSWORD APP_DB_PASSWORD; do
  value=$(openssl rand -hex 48)
  printf '%s=%s\n' "$key" "$value" >> "$temp"
done
ln "$temp" .env
echo "Created private .env. Keep it with your installation."
