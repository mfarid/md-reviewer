#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
test "$(uname -m)" = arm64
python=${PYTHON:-.venv/bin/python}
output="$PWD/releases/macos"
app="$output/MD Reviewer.app"
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
npm --prefix web run build
PYTHONPATH="$PWD/backend:$PWD/macos" PYINSTALLER_CONFIG_DIR="$stage/cache" "$python" -m PyInstaller --noconfirm --onedir --name reader-server \
  --distpath "$stage/dist" --workpath "$stage/work" --specpath "$stage" \
  --paths "$PWD/backend" --paths "$PWD/macos" \
  --hidden-import desktop_settings --collect-submodules reviews \
  --collect-submodules rest_framework --collect-submodules django.contrib.auth \
  --collect-submodules django.contrib.sessions --collect-submodules django.contrib.contenttypes \
  --collect-submodules django.core.management.commands --hidden-import django.db.backends.sqlite3.base \
  --hidden-import django.template.loaders.filesystem --hidden-import django.template.loaders.cached \
  --hidden-import django.template.backends.django --hidden-import django.contrib.auth.context_processors \
  --collect-submodules config --collect-submodules django.middleware \
  --hidden-import whitenoise.middleware \
  --add-data "$PWD/web/dist:dist" --add-data "$PWD/backend/templates:templates" macos/server.py
mkdir -p "$stage/app/Contents/"{MacOS,Resources}
cp macos/Info.plist "$stage/app/Contents/"
/usr/libexec/PlistBuddy -c "Add :MDReviewerBuildDate string $(date -u '+%Y-%m-%d %H:%M UTC')" "$stage/app/Contents/Info.plist"
cp macos/AppIcon.icns "$stage/app/Contents/Resources/"
mv "$stage/dist/reader-server" "$stage/app/Contents/Resources/"
cp LICENSE "$stage/app/Contents/Resources/"
"$python" macos/smoke.py "$stage/app/Contents/Resources/reader-server/reader-server"
cp macos/App.swift "$stage/main.swift"
swiftc -module-cache-path "$stage/swift-cache" -target arm64-apple-macos14.0 -O "$stage/main.swift" macos/LocalImages.swift -o "$stage/app/Contents/MacOS/MDReader"
codesign --force --sign - "$stage/app"
mkdir -p "$output"
if [ -e "$app" ]; then mv "$app" "$stage/previous.app"; fi
ditto "$stage/app" "$app"
mkdir "$stage/image"
ditto "$app" "$stage/image/MD Reviewer.app"
ln -s /Applications "$stage/image/Applications"
mkdir "$stage/image/Command Line"
install -m 755 macos/mdreviewer "$stage/image/Command Line/mdreviewer"
install -m 755 "macos/Install mdreviewer.command" "$stage/image/Install mdreviewer.command"
hdiutil create -ov -fs HFS+ -format UDZO -volname 'MD Reviewer' -srcfolder "$stage/image" "$output/MD-Reviewer-Apple-Silicon.dmg"
(cd "$output" && shasum -a 256 MD-Reviewer-Apple-Silicon.dmg > SHA256SUMS)
