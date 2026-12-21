# MD Reviewer for Apple Silicon

## First build

- Package the existing reader in a macOS window using WKWebView. Bundle Python and the compiled frontend in the app.
- Use a private SQLite workspace in Application Support. Start an authenticated loopback process on an OS-assigned port and tie its lifetime to the app. Keep the Docker workspace separate. Move individual documents through their existing JSON backups.
- Deliver an Apple Silicon app and a drag-to-Applications disk image. Smoke-test launch on this Mac, import Markdown, save a comment and confirm it survives relaunch.

## Follow-up before general distribution

Verify the full revision, backup, restore and interrupted-write workflows on a clean Mac. Add a wider macOS compatibility check, test upgrades against existing SQLite workspaces and sign and notarize the installer with Developer ID credentials.

## Install the preview

Open the disk image, drag **MD Reviewer** into **Applications**, then double-click it in Finder. The preview targets Apple Silicon and macOS 14 or later. It is locally signed for this test build. Developer ID signing and notarization are part of the distribution follow-up.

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
