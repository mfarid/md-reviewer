# macOS 1.2.0 preview (build 3)

Built on 2026-12-24 for Apple Silicon, macOS 14 or later. Distributed as [v1.2.0-macos-preview.1](https://github.com/mfarid/md-reviewer/releases/tag/v1.2.0-macos-preview.1).

This update adds rich Markdown images and bundled Mermaid, full-width focus, named workspaces, document moves/removal, wrapping tables and a paginated searchable library. The native wrapper implements the workspace-name prompt. Companion raster images can be embedded during import; the existing 1 MiB document limit includes embedded images. Remote images require network access.

## Upgrade and storage

Quit MD Reviewer (or the older MD Reader) before replacing the app. Back up `~/Library/Application Support/MD Reader/workspace.sqlite3` while the app is closed, then install MD Reviewer in Applications. Remove the older app bundle from Applications if both names are present; keep your backup separately.

The storage directory and bundle ID (`io.github.mfarid.mdreader`) remain unchanged. Existing documents, revisions, reviews, drafts and reading positions are retained, and documents are assigned to **Personal** on upgrade. Create additional workspaces and move documents from the library.

## Verification

- 32 backend tests on isolated SQLite, 8 frontend tests, type checks, production build and migration checks passed.
- An isolated Chrome flow checked workspace creation, images, Mermaid, focus width, table containment and document removal.
- The frozen-server import/comment/restart smoke test passed.
- `macos/verify_upgrade.py` migrated a disposable copy of an existing desktop database and compared every pre-existing row and column, including source, comments, approvals, drafts and reading positions. No existing values changed; workspace assignments and Django model metadata were added.
- Code-signature and disk-image verification passed. The native wrapper compiled successfully. Native window launch was not verified because Computer Use permissions were unavailable. PostgreSQL/container checks were not run because Docker was stopped.

The build remains ad hoc signed, without notarization. See the [installation guide](macos-app-plan.md#install-the-preview) for checksum verification and first-launch steps.

For rollback, quit the app first, save a new backup of any reviews added since upgrading, restore the pre-upgrade SQLite backup, and use the previous app. Restoring an older backup discards later reviews unless they have been saved separately.
