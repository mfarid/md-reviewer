# MD Reviewer for Apple Silicon

## First build

- Package the existing reader in a macOS window using WKWebView. Bundle Python and the compiled frontend in the app.
- Use a private SQLite workspace in Application Support. Start an authenticated loopback process on an OS-assigned port and tie its lifetime to the app. Keep the Docker workspace separate. Move individual documents through their existing JSON backups.
- Deliver an Apple Silicon app and a drag-to-Applications disk image. Smoke-test launch on this Mac, import Markdown, save a comment and confirm it survives relaunch.

## Follow-up before general distribution

Verify the full revision, backup, restore and interrupted-write workflows on a clean Mac. Add a wider macOS compatibility check, test upgrades against existing SQLite workspaces and sign and notarize the installer with Developer ID credentials.

## Install the preview

1. Download both `MD-Reviewer-Apple-Silicon.dmg` and `SHA256SUMS` from the [official GitHub preview](https://github.com/mfarid/md-reviewer/releases/tag/v1.2.0-macos-preview.1). This build targets Apple Silicon and macOS 14 or later.
2. From the folder containing both files, run `shasum -a 256 -c SHA256SUMS` in Terminal. Continue only if the disk image reports `OK`.
3. Open the disk image, drag **MD Reviewer** into **Applications**, then double-click it in Finder.
4. The preview is ad hoc signed and has no Apple notarization. If macOS blocks it for that reason, and you trust the download, go to **System Settings → Privacy & Security → Open Anyway** after the first launch attempt. Confirm the prompt for MD Reviewer. If macOS identifies the app as malware or says it was damaged, stop. If the option is unavailable, use the [Docker setup](../README.md#run-from-source-with-docker). [Apple’s Gatekeeper instructions](https://support.apple.com/en-us/102445)

To bring across an existing document, export its JSON backup from the Docker edition and use **Restore JSON as new document** in the Mac app. The rename reuses the original desktop workspace. The app keeps its database in `~/Library/Application Support/MD Reader/workspace.sqlite3`.

## Build on an Apple Silicon Mac

Install the Xcode command-line tools, Node, npm and Python 3.13. From the project root run:

```sh
python3.13 -m venv .venv
.venv/bin/pip install -r backend/requirements.txt pyinstaller==6.20.0
npm --prefix web ci
./macos/build.sh
```

The build runs the frozen server smoke test against a temporary database and writes the app and disk image to `releases/macos/`.

## 1.2.0 preview

The 2026-12-24 rebuild and preservation checks are recorded in [macOS 1.2.0 preview](macos-1.2.0-local.md). To rehearse an upgrade against a saved SQLite backup without touching that backup, run:

```sh
.venv/bin/python macos/verify_upgrade.py 'releases/macos/MD Reviewer.app/Contents/Resources/reader-server/reader-server' /absolute/path/to/workspace-backup.sqlite3
```
