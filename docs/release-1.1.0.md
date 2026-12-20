# MD Reader 1.1.0

20 December 2026 · [Reader guide](reader-improvements.md) · [Offline installation](offline.md)

This release adds document search, source-line coverage, review icons, collapsible panels, inline comment markers and comparisons between any two saved versions. Existing accounts, source files, snapshots and JSON backups use the same schema as 1.0.0. Refresh any open tabs after the upgrade once drafts have saved.

## Verification

The production build passed Vue type checks, 8 frontend tests, the Django migration check and 30 backend tests. The main JavaScript bundle was 97,401 gzip bytes excluding the comparison worker. Search tests check account isolation and exclude past revisions. Coverage tests check multiline paragraphs, CRLF, blank lines, duplicate comments, notes on approved lines and revoked approvals.

Chrome on macOS exercised panel persistence, keyboard navigation, mobile overlays, draft anchoring, search by title and current text, line progress and changing comparison pairs without changing the active revision. Tests also covered clipboard denial, JSON restore, untrusted Markdown, retry after a failed save and recovery of a stale draft.

A disposable 1.0.0 project retained its source and comments after upgrading to 1.1.0. Restoring the matching pre-upgrade dump into another volume with 1.0.0 passed the same read and revision checks. The first rollback check timed out during sign-in. A fresh run of both steps passed without changing the test timeout.

The five warm Chrome runs on a 100-section, 102,400-byte document had median times of 444 ms to open the outline, 28 ms to switch sections and 306 ms to compare versions. The 6,000-line stress case displayed both complete sources in 1,449 ms. Other local tests were running concurrently.

## Offline artifacts

The local build puts the archives and corresponding checksum files in the ignored releases directory. The source repository excludes these large binaries and all local workspaces. The following SHA-256 values identify this build only. Rebuilding the archives can change them.

| File | SHA-256 |
|---|---|
| mdreader-1.1.0-arm64.tar.gz | `67972488d6956d35dce88e021ed0537e338aede7c4585a708b5a98d3a5fa5521` |
| mdreader-1.1.0-amd64.tar.gz | `138f619bf70f4084f5d5d7c73ffddda6d13934394b070c4a00c30bf6f182dc79` |

Both archives passed checksum verification, installation with new secrets and empty volumes, restart, JSON round trip and database recovery. The services ran on an internal Docker network from startup. Chromium 148, Firefox 150 and WebKit 26.4 passed on arm64. Chromium also passed against the amd64 services running under Docker emulation. The tests used the same Apple Silicon Mac. Native Safari and a separate disconnected Intel Mac remain unverified.
