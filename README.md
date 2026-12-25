# MD Reviewer

**macOS preview 1.4.0 · Docker release 1.1.0** · [MIT license](LICENSE) · [Reader guide](docs/reader-improvements.md) · [Offline installation and recovery](docs/offline.md) · [Release checks](docs/release-1.1.0.md) · [Review plan](review-tool-plan.md)

MD Reviewer is an open-source Markdown review app that runs on your computer. Read Markdown, collect change requests, copy feedback and compare revisions without an AI account. The original file stays untouched.

## Quick start

### Install on macOS (Apple Silicon)

1. Quit all copies of MD Reviewer. Download and open the [macOS disk image](https://github.com/mfarid/md-reviewer/releases/download/v1.4.0-macos-preview.1/MD-Reviewer-Apple-Silicon.dmg).
2. Drag **MD Reviewer** into **Applications**. Launch it there. See the [Mac app guide](docs/macos-app-plan.md) for first-launch instructions.
3. For Terminal access, double-click **Install mdreviewer.command** in the disk image. It installs the shortcut in `~/.local/bin` without administrator access. If needed, it offers to add that folder to your zsh or bash PATH.
4. Open a new Terminal window and run either command with your own file.

```sh
mdreviewer README.md
mdreviewer "/absolute/path/to/My Notes.md"
```

If macOS blocks the installer, open Terminal and run `bash "/Volumes/MD Reviewer/Install mdreviewer.command"` after verifying the [disk image checksum](https://github.com/mfarid/md-reviewer/releases/tag/v1.4.0-macos-preview.1). The standalone launcher is also in the disk image’s **Command Line** folder.

Drop a Markdown file into the **New document** area or click **Choose file** to start reading immediately. Select **Open by path** or press **⌘O** to paste an absolute path in the app. Each path or Terminal open creates a new review in the last selected workspace. Use Documents to resume a review. For a review imported without its images, choose **Locate original Markdown** once to save them. See [Image import and file opening](docs/image-import.md).

### Run from source with Docker

Install Git, Docker with Compose, and OpenSSL. Start Docker and run these commands in a POSIX shell. The first build needs internet access. Python, Node and PostgreSQL run in containers.

```sh
git clone https://github.com/mfarid/md-reviewer.git
cd md-reviewer
./scripts/init-local.sh
docker compose up --build --wait
docker compose exec app python manage.py create_local_user
```

Choose a local username and password, then open [MD Reviewer](http://127.0.0.1:8080/). Drop a Markdown file on **New document** or select **Choose file**. Public registration is disabled. Keep the generated `.env` file private and preserve it for restarts.

### Skip sign-in on your machine

Sign-in is required by default. To open the workspace directly, set `MDREADER_LOCAL_USER` in `.env` to your existing local reviewer username, for example `MDREADER_LOCAL_USER=farid`. The app opens that account's existing documents and saves new reviews under the same account. On a fresh install, create the reviewer using the quick-start command first.

Run `docker compose up --build --wait` to apply the setting. Keep the app bound to `127.0.0.1` because anyone who can reach it can access the configured workspace. Clear the setting and rerun the command to require sign-in again.

## Find and read documents

Search **Recent documents** by title or select **Include document text**. In the reader, toggle **Outline** and **Comments** independently, or use **Focus** to hide both. Select a red comment icon to inspect open requests. Progress counts nonblank source lines, with overlaps between reviewed and commented lines counted once.

## Review and submit feedback

1. Drop a UTF-8 file onto **New document** or click **Choose file**. The review opens immediately. Use **Open folder** for Markdown with local images. If the folder has several Markdown files, select one from the list. Files can be up to 1 MiB and 5,000 sections. A leading `# Title` names the document, each `## Heading` starts a section, and introductory text gets its own section. If there are no H2s, the shallowest remaining heading level is used.
2. Use the outline to search and filter. Choose **Comment** for the whole section or the speech bubble beside a paragraph for a quote. Select **Change request** or **Private note**. **Draft saved** means you can resume later. Press **Save comment** or Cmd/Ctrl+Enter to include a request in feedback.
3. Choose **Preview feedback** at any time. Inspect the exact Markdown and use **Copy feedback** or **Download Markdown**. Only open change requests appear. The full original is optional. Paste the result into a local editor or a chat of your choice. If you use a hosted service, anything you paste leaves your Mac. Nothing is sent automatically.
4. Choose **Add revision** to edit a copy, paste the full revised Markdown, or import a file. Use **Preview revision** for a change report before saving. The local editor autosaves separately. Pasted and imported revisions stay temporary until you save the version. Canceling an import leaves your autosaved copy in place.
5. Inspect the changes, then choose **Save version**. New revisions open on changed, added or moved sections when present. Use **Show all sections** to bring back the entire outline. **View changes** opens a section diff, and **Compare versions** includes the entire source. Use **Original version**, **Previous version** or the **From** and **To** selectors to compare any two saved versions. **History & backup** also compares any older version against the current one.
6. A change request revokes approval. Resolving the last request leaves the section pending. Check **Unplaced** for earlier comments that need manual reassignment or resolution. Under **Removals & title**, inspect previous text and comments and acknowledge each deletion or title change. **Mark review complete** becomes available once all sections are approved, all requests resolved and all review items acknowledged. Copying feedback never resolves a request.

## How revision comparison works

- Give each review heading a stable unique ID such as `## [S03] Recovery`. Without an ID, a unique exact heading path is used. A repeated ID or ambiguous path is treated as a removal and an addition. The [example prompt](docs/prompts/create-reviewable.md) is optional.
- Only an identical, unmoved section can retain its approval. Line endings are normalized. A single digit, extra space, indentation change or heading edit revokes approval. Inserting a section above existing ones does not move them. Reversing the order flags every participant. An edited section can also count as moved.
- Use **Lines**, **Words** (for shorter selections) or **Side by side** in the report. **Show whitespace** makes spaces, tabs and newlines visible. If highlighting exceeds its time budget, the app displays both sources. Nonadjacent and pre-upgrade versions support full-source comparison. New consecutive revisions also get section reports.
- Open comments follow unambiguous exact quotes within the matched section. For duplicates the reader checks surrounding text. Section-level comments without quotes, missing quotes and ambiguous matches stay unplaced. Removed sections remain available even when you save another revision without acknowledging them. Acknowledging a removal never resolves a request.

Reopen a document to resume the saved section and filter. If a save conflicts with another tab, download unsaved drafts before reloading. Restore those drafts by copying text from the downloaded file. The separate JSON project backup below includes drafts already saved on the server.

## Offline installation

For an offline Mac, [build the archives](#packaging-and-release) on a connected machine. Copy the archive for the Mac's processor and its matching `.sha256` file from the generated `releases/` directory. Follow [the offline guide](docs/offline.md). Keep your documents and backups private.

To change a local password, run `docker compose exec app python manage.py changepassword USERNAME`.

## Backups and upgrades

- **History & backup → Download JSON backup** includes source, history, comments, private notes, decisions, drafts and reading positions. **Documents → Restore JSON as new document** validates a file up to 20 MiB and creates a separate project. Deleting a document removes its stored history and drafts. Previously downloaded files remain on disk.
- For a full backup including accounts, run the following from the project directory. Choose a directory on encrypted storage. Only use trusted database dumps. The drill restores into a fresh disposable PostgreSQL instance, checks counts before and after migration, tests sign-in and export, then removes that temporary instance.

```sh
dump=$(./scripts/backup.sh "$HOME/MDReaderBackups")
./scripts/restore-test.sh "$dump"
```

Back up before upgrades and after important reviews. Keep the previous image and a matching dump for rollback. For upgrades from an earlier release, save open comments first, build with `docker compose build app`, rehearse the new image with the restore drill, then run `docker compose up --no-build --pull never --wait` and refresh the page. Comments from 0.1 become change requests. Choose **Make private** to exclude one from feedback. Version 1.1 accepts earlier JSON backups. It leaves existing decisions in place and calculates approval carryover on new revisions. Keep PostgreSQL major upgrades separate.

## Stop and resume offline

```sh
docker compose stop
docker compose up --no-build --pull never --wait
```

`docker compose down` removes containers and networks but retains the PostgreSQL volume `mdreader_data`. **Do not use `docker compose down -v`** unless you intend to erase your accounts, documents and comments. Docker resets can also erase them. Preserve the private `.env` created at setup. Re-running the script leaves it unchanged. Regenerating it breaks database access for an existing volume.

The app serves compiled Vue and Django via Gunicorn and WhiteNoise. Only the app publishes a port, on loopback. PostgreSQL 17 uses an internal network and a separate non-superuser application role. Input HTML and document links remain inert. Web images load from their URLs; embedded images work offline. Mermaid is bundled locally. No external AI, analytics, fonts or scripts are used. Use a trusted local machine and protect the volume and backups with disk encryption.

## Verification

```sh
./scripts/test.sh
docker compose build app
./scripts/smoke.sh
```

The Docker test runner performs Vue type checks, Vitest, the production build, migration checks and pytest on disposable PostgreSQL. Docker may reuse unchanged successful build layers.

The smoke test uses both cached images and an ephemeral loopback port. It verifies port bindings, disconnects the app from its outward-facing network, saves a comment, recreates both containers, recovers the comment, checks a text change and a deletion, then restores the project under a fresh account.

Optional browser verification uses local Node, Playwright and Chrome. Run `./scripts/browser-check.sh` with Playwright available to Node. Both checks use separate temporary Compose projects and remove their own test volumes.

## Packaging and release

Run `./scripts/package.sh` on a connected build machine with Docker Buildx and both Linux architectures available. It writes a separate archive and checksum per architecture to `releases/`. Distribute the expected SHA-256 through a trusted channel. Keep previous releases in separate folders.

Run `./scripts/test.sh --release` to build the test and runtime images, run the smoke and upgrade drills, regenerate the archives and test fresh installs in Docker with Chromium, Firefox and WebKit. The upgrade drill expects the previous local image `mdreader:1.0.0`. For an existing archive with the test runner built, use `./scripts/check-package.sh mdreader-1.1.0-arm64.tar.gz` or its amd64 equivalent. An optional list of engines limits the run. The temporary test configuration removes published ports and attaches both services and the browser to a single internal network. It never needs the live review database.

For a host performance check, run `REVIEW_PERF=1 ./scripts/browser-check.sh` with Chrome and the locked Playwright package available to Node. See the [release record](docs/release-1.1.0.md) for the results and remaining physical device checks.

## Contributing

Issues and pull requests are welcome. Use synthetic examples when reporting bugs. Keep credentials, private documents and backups out of issues, screenshots and commits. Run `./scripts/test.sh` before submitting code changes.

## License

MD Reviewer is available under the [MIT License](LICENSE). Third-party dependencies retain their own licenses.

Project contact is [farid.iflex@gmail.com](mailto:farid.iflex@gmail.com).

## Workspaces and rich Markdown

Choose or create a named workspace on the Documents page. Existing documents are placed in **Personal**. Each workspace has its own searchable library, with 20 documents per page; text search includes the current revision. Use **Move to…** to reorganize documents and **Remove** to delete a document and its review history after confirmation. Original files on disk are untouched. JSON document backups can be restored into the selected workspace.

Markdown images support HTTP/HTTPS URLs and embedded PNG, JPEG, GIF, WebP, AVIF and SVG images. On macOS, **Choose file** automatically includes images beside the Markdown or in subfolders. In an existing review, **Locate original Markdown** saves missing images with that version. In a browser, use **Open folder** to include local images. The reader resolves image paths relative to the selected document. The 1 MiB document limit includes embedded images. Remote images need network access. Fenced `mermaid` blocks render locally, with source available when syntax is invalid. Tables use content-based column widths, wrap long values and scroll within the reader when needed. Closing both panels expands the reader across the available width.
