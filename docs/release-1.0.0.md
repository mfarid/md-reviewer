# MD Reader 1.0.0 release checks

20 December 2026 · MacBookPro18,3 · Docker Desktop · PostgreSQL 17.12 on Debian Bookworm

[Installation, upgrade and recovery](offline.md) · [Build and test commands](../README.md#packaging-and-release)

## Offline archives

| Archive in releases/ | SHA-256 |
|---|---|
| mdreader-1.0.0-arm64.tar.gz | `985b683e553b786f426a547f3b1dcdc1d2fd0d88f189a5881dadc91cbaf2eae7` |
| mdreader-1.0.0-amd64.tar.gz | `9bdcf37ffa133a80dc940c5dec61a87b72af7e491c97a9ae641a701ea210a8a4` |

These hashes identify this build. Repackaging can change the archive even if the source is unchanged. The external checksum covers the archive. An internal manifest covers the images and supplied files. Each image has an architecture-specific tag and verified image ID. The PostgreSQL source digest is pinned in compose.yaml. Both archives contain all 13 layers for each image. Installer tests rejected altered Compose files before secret initialization.

## Results

- Vue type checks, 8 frontend tests, production build, Django migration check and 28 backend tests passed. Tests cover input boundaries, authorization, Host, Origin, CSRF, interrupted transactions, matching, approval and export.
- Loaded both archives on the same Docker Desktop host. Each started in a new project with new secrets, an empty database volume, no published ports, internal networking from first boot, builds disabled and pulls disabled. The separate browser runner shared the app's loopback. The Mac stayed online. The standard port test separately verified loopback access and no published PostgreSQL port.
- On arm64, Chromium 148, Firefox 150 and WebKit 26.4 passed. The amd64 app and database ran under Docker emulation with Chromium. Host Chrome 159 also passed on loopback. These were synthetic review flows with Markdown upload, paragraph and section requests, draft resume, private note exclusion, clipboard denial and download, revision comparison, removal acknowledgement, JSON restore and keyboard navigation at 390 px.
- Both installations recovered the original text and comment after container recreation. Database backups restored to disposable volumes and passed sign-in and export checks. A separate rehearsal upgraded 0.4.0 in place and ran 0.4.0 again on a fresh volume restored from the matching pre-upgrade dump.
- No external page request or unexpected Python socket event was observed in the isolated checks. Remote Markdown links, image references, raw HTML and code stayed inert. App and database logs contained none of the tested source, comment or password markers. The session cookie had HttpOnly and SameSite Strict. A failed draft save could be retried. A stale tab could download its draft without replacing the first tab's saved comment.

## Performance

Chrome 159 on macOS, one warm-up and five measured runs on a 102,400-byte file with 100 sections. Measurements start with the action and end after the corresponding DOM update and a rendering frame. Comparison changes one digit and includes the preview request and worker. File selection and typing are excluded.

| Action | Five warm runs in ms | Median | Target |
|---|---|---|---|
| Open outline | 186, 147, 115, 207, 116 | 147 ms | <1,000 ms |
| Switch to last section | 62, 62, 63, 62, 61 | 62 ms | <100 ms |
| Compare versions | 105, 138, 195, 118, 130 | 130 ms | <2,000 ms |

Initial JavaScript measured 92,637 bytes with Python gzip, below the 200,000-byte build limit excluding the lazy comparison worker. A separate stress test replaced all 6,000 identical lines. Both complete files appeared side by side in 2,632 ms. Playwright timed out filling the large multiline field during the first attempt. The stress result covers file import. Ordinary paste was tested in the browser workflow.

## Remaining manual checks

- Native Safari access was unavailable because macOS denied Computer Use permission. In Safari on a test installation, sign in, open **Try example**, save a request, leave a second request as a draft, reload and confirm it resumes. Save it, download both via **Preview feedback**, then edit a copy under **Add revision**. Preview and save the revision, reopen the document and compare the two versions. Confirm the JSON backup restores separately.
- For hardware confirmation, repeat the [offline installation](offline.md) with Docker already installed on a disconnected Intel Mac. The amd64 test here used emulation on Apple Silicon. A separate physical machine was unavailable.
