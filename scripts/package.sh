#!/bin/sh
# Build on a connected Docker host. Stage only the runtime allowlist.
set -eu
cd "$(dirname "$0")/.."
app=$(awk '$1=="image:" && $2 ~ /^mdreader:/ {print $2}' compose.yaml)
postgres=$(awk '$1=="image:" && $2 ~ /^postgres:/ {print $2}' compose.yaml)
case "$postgres" in *@sha256:*) ;; *) exit 1 ;; esac
version=${app#*:}
test -n "$version"
mkdir -p releases
stage=$(mktemp -d "$PWD/releases/.stage.XXXXXXXX")
trap 'rm -rf "$stage"' EXIT
export COPYFILE_DISABLE=1
for cpu in arm64 amd64; do
  name=mdreader-$version-$cpu
  dir=$stage/$name
  mkdir -p "$dir/scripts"
  docker buildx build --platform "linux/$cpu" --load -t "$app-$cpu" .
  db=mdreader-postgres:17.12-$cpu
  printf 'FROM %s\n' "$postgres" | docker buildx build --platform "linux/$cpu" --load -t "$db" -
  docker run --platform "linux/$cpu" --network none --pull never --rm "$db" postgres --version | grep -E ' 17\.12( |$)'
  for tag in "$app-$cpu" "$db"; do
    test "$(docker image inspect -f '{{.Architecture}}' "$tag")" = "$cpu"
    docker image inspect -f '{{.Id}}' "$tag" | sed "s|^|$tag |" >> "$dir/images.txt"
  done
  docker image save -o "$dir/review-images.tar" "$app-$cpu" "$db"
  sed -e '/^    build: /d' -e "s|image: $postgres|image: $db|" -e "s|image: $app$|image: $app-$cpu|" \
    -e "/^    image: /a\\
    platform: linux/$cpu\\
    pull_policy: never
" compose.yaml > "$dir/compose.yaml"
  cp compose.check.yaml "$dir/"
  cp docs/offline.md "$dir/README.md"
  cp scripts/install.sh "$dir/"
  for file in init-local.sh init-db.sh backup.sh restore-test.sh verify-restore.py smoke.sh smoke.py; do
    cp "scripts/$file" "$dir/scripts/"
  done
  (
    cd "$dir"
    shasum -a 256 README.md compose*.yaml install.sh images.txt scripts/* review-images.tar > SHA256SUMS
    cd ..
    tar -czf "$name.tar.gz" "$name"
    shasum -a 256 "$name.tar.gz" > "$name.tar.gz.sha256"
    mv "$name.tar.gz" "$name.tar.gz.sha256" ../
  )
done
