#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
project=mdreader-ui-$(openssl rand -hex 8)
stack() { docker compose -p "$project" -f compose.yaml -f compose.check.yaml "$@"; }
cleanup() {
  stack down
  docker volume rm "${project}_data" >/dev/null
}
trap cleanup EXIT
stack up --no-build --pull never --wait
export REVIEW_PASSWORD=$(openssl rand -hex 24)
stack exec -T -e REVIEW_PASSWORD app python manage.py shell -c 'import os
from django.contrib.auth import get_user_model
get_user_model().objects.create_user("pilot", password=os.environ["REVIEW_PASSWORD"])'
export REVIEW_URL="http://$(stack port app 8000)"
node web/tests/browser.cjs
