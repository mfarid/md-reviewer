#!/bin/sh
set -eu
umask 077
dest=${1:?Choose a backup directory}
mkdir -p "$dest"
dest=$(cd "$dest" && pwd)
cd "$(dirname "$0")/.."
temp=$(mktemp "$dest/.mdreader.XXXXXXXX")
trap 'rm -f "$temp"' EXIT
docker compose exec -T db pg_dump -U bootstrap -Fc mdreader > "$temp"
docker compose exec -T db pg_restore --list < "$temp" >/dev/null
file="$dest/mdreader-$(date +%Y%m%d-%H%M%S)-${temp##*.}.dump"
mv "$temp" "$file"
printf '%s\n' "$file"
