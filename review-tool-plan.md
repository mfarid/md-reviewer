# AI output review tool

**Run the complete review workflow on your Mac with Docker Compose.** Paste a long answer, read its summary, leave comments, export feedback and compare the next draft. All of this works with the network disconnected after setup. No AWS account, AI API key or external assistant is required.

| Decision | Version 1 |
|---|---|
| Frontend | Vue 3, TypeScript, Vite and plain CSS. Serve compiled assets locally |
| Backend | Python, Django and Django REST Framework |
| Data | Local PostgreSQL with a persistent Docker volume and file backups |
| Deployment | Two running containers. One browser address at http://127.0.0.1:8080 |
| AI | Use a supplied summary or an excerpt. Edit locally or use a separately installed local model |
| Effort | 9–13 developer-days to pilot, 15–23 total for the local MVP |

**Start here.** Prove the smallest complete loop first. Open a plan, comment on one section, restart the containers and recover the comment. Then measure whether the review process saves time compared with a good prompt alone.

**Jump to** [Delivery plan](#delivery-plan) · [Local Docker setup](#local-docker-setup) · [Review workflow](#review-workflow) · [Frontend](#frontend-architecture) · [Markdown](#markdown-rules) · [Data](#local-data) · [Python API](#python-api) · [Prompts](#feedback-and-prompts) · [Comparison](#revision-comparison) · [Checks](#release-checks) · [Pilot](#pilot) · [Optional RDS](#optional-rds) · [First task](#first-task)

## Delivery plan

Estimates assume one developer familiar with Vue, Django and Docker, a single local reviewer and desktop browsers. Each phase includes tests. Allow additional calendar time for pilot feedback. Hosted accounts, collaboration, bundled model inference and AWS deployment are separate work.

| Phase | Effort | What to build | Exit test |
|---|---|---|---|
| 1. Local foundation | 3–4 days | Compose, Python application, database migrations, local sign-in, Vue build, import and one section comment | Start from an empty volume. Save a comment and recover it after recreating the containers |
| 2. Read and review | 3–4 days | Summary, outline, source view, decisions, paragraph comments, drafts and resume | Close and reopen the browser. Continue from the last section without losing notes |
| 3. Respond | 3–5 days | Feedback preview, file export, local revision editor, JSON restore and database backup | With Wi-Fi off, export two requests, revise a copy and restore a project into a clean workspace |
| 4. Verify | 3–5 days | Section matching, text differences, moved or removed content and unresolved comment handling | A one-digit change invalidates approval. A deletion remains visible |
| 5. Package and release | 3–5 days | Offline image bundle, upgrade and recovery drill, cross-browser, privacy and performance checks | A second offline installation passes the full workflow using only packaged resources |

**Pilot after phase 3.** Use the local editor and manual full-text comparison first. If working with comments already saves time, add automated change detection. Protect the original document and all feedback throughout.

## Local Docker setup

### What runs on the machine

| Component | Implementation | Exposure |
|---|---|---|
| Browser | Vue production bundle with local styles, fonts, parser and comparison library | One origin at 127.0.0.1 on port 8080 |
| app | Multi-stage build compiles Vue with Node and Vite. Final Python image serves the built page and hashed assets with Django, WhiteNoise and Gunicorn. Django handles /api/v1/ | Publish only `127.0.0.1:8080:8000`. Gunicorn listens on port 8000 inside the container |
| db | PostgreSQL 17, pinned to a tested patch and digest when packaging. Mount a named volume at `/var/lib/postgresql/data` | Reachable by app at `db:5432` on the private Compose network. No published DB port |
| Host files | User-selected Markdown, JSON project exports, database dumps and offline image archives | The user controls file selection. No home-directory mount or Docker socket in the app |

Bundle the frontend into the application image so only two services stay up. Keep frontend and backend source directories separate. No host Python, Node, PostgreSQL, external identity provider, S3, Redis or queue is needed for normal use. Provide a development override for hot reload later. Test releases using the packaged images.

### Startup contract for the implementation

1. Pin dependencies with lockfiles. Supply `compose.yaml`, a multi-stage Dockerfile, `.env.example`, a secret initialization script and a short README. Use a stable Compose project name and named volume. Keep secrets, local exports and dumps out of Git and the Docker build context.
2. Generate unique local secrets once with a bundled script. Preserve them across restarts. Separate the database bootstrap role from the non-superuser application role. Use a first-run local user command with an interactive password prompt. Disable public registration.
3. Gate app startup on the database health check using `pg_isready` and `service_healthy`. Run migrations once in the single app entrypoint before starting Gunicorn. Fail visibly if migrations fail. Return readiness only after a database query succeeds. Include a health check using the Python standard library.
4. Bind only to loopback. Use a private network for the database, validate Host and Origin, require CSRF protection on writes and use local session authentication. Verify that the database cannot be reached on a host port. Test the published port on Docker Desktop for Mac with external network access disabled.

### Proposed commands for the finished repository

These are implementation targets. The application and scripts still need to be built.

```bash
# First source build on a connected machine with Docker Compose
./scripts/init-local.sh
docker compose up --build --wait
docker compose exec app python manage.py create_local_user

# Open http://127.0.0.1:8080 in a browser
# Stop, then resume with cached images and the same data
docker compose stop
docker compose up --no-build --pull never --wait
```

**Fully offline installation.** For a machine that cannot download dependencies, prepare a release on a connected build host. Package the app image and matching PostgreSQL image with `docker image save`, along with the Compose file, scripts and checksums. Use explicit image tags in Compose. Supply native arm64 for Apple Silicon and amd64 for Intel. Test each advertised platform. On a clean machine with Docker and Compose installed, verify checksums, run `docker image load -i review-images.tar`, initialize secrets, start with the offline command above and create the local user. The release must contain every required runtime asset.

**Offline acceptance test.** Disconnect the network before first launch of the loaded bundle. Import, read, comment, restart, export feedback, edit a draft, compare, back up and restore. Verify no external network attempts by the app or page. Do not require a license check, analytics, a CDN or a hosted model. Test clipboard denial using the download fallback.

### Local revisions without an AI account

The default path is a local Markdown editor with a “Create revision from copy” action. Let the user edit a duplicate, inspect changes and save a new immutable snapshot. Also support import from a local text editor. If the user already runs a local model, the same exported prompt can be pasted into it manually. An external AI chat is optional and takes content outside the local boundary. Never send it automatically. Automated reasoning and AI-written summaries are outside the core release.

## Review workflow

### A. Start a review

Offer a paste area, a file picker for UTF-8 Markdown or plain text, and a recent documents list. Make **New document** and **Add revision** distinct actions. An imported file is a snapshot. The app never writes back to the source file.

Show the document title, number of sections and local save status. For new users, include a short example with a sample revision so they can try the complete workflow before using their own material.

### B. Read what matters first

- **First screen** shows the supplied summary, any explicitly labelled decisions or risks, and the outline. If no summary exists, show a short excerpt labelled “Opening text”. Keep the full source one click away.
- **Left pane** lists headings, review states and comment counts. Add filters for pending, changes requested, changed and all. Show the active filter and how many sections it hides.
- **Reading pane** opens one section at a time by default. Offer expand all, next pending, previous section, search across collapsed sections and a source view. Keep code horizontally scrollable.
- **Comment drawer** opens from a section heading or paragraph action. Include the quoted text, comment, edit, resolve and reopen. Use a single reading column with a slide-out outline on narrow screens.

### C. Record a decision

Use three states. **Pending** is the default. **Reviewed** means the user accepted this exact section. **Changes requested** requires a written request. A note is independent of the decision. Adding a change request to a reviewed section revokes its approval. Resolving the last request returns that section to pending until the reviewer accepts it.

Show “4 of 7 reviewed · 2 need changes · 1 pending”. Count each reviewable section once. Expanding, scrolling or copying feedback never marks anything reviewed. Keep removed sections in a separate acknowledgement list. Allow feedback at any time, but require all current sections reviewed, all removals acknowledged and all blocking requests resolved to mark the revision complete.

### D. Close the loop

Preview feedback grouped by heading. Open **Create revision from copy** to edit locally, or export feedback and import the revised Markdown under **Add revision**. During the pilot, provide the old and new source side by side. Start the next review with changed and new sections, removals, and any outstanding work from the prior draft. Let the user switch back to the full document immediately.

## Frontend architecture

**Use Vue 3 with the Composition API.** Your team can reuse existing Vue experience. Keep the application small with compiled components, native HTML controls, CSS variables and a few focused modules. A single workspace and a document list can share one application shell.

| Concern | Choice | Boundary |
|---|---|---|
| Build and UI | Vite, TypeScript in strict mode, Vue single-file components | No SSR, UI suite or global state library initially |
| Markdown | markdown-it token stream with raw HTML disabled | One parser drives the outline, block anchors and display |
| Persistence | Same-origin JSON API and a small typed client | Keep all network access behind a repository. Django owns persistence |
| Comparison | Lazy-load the diff package (jsdiff) for line and word differences | Compare source text. Display changed text as escaped content |
| Verification | Vitest, Vue Test Utils and Playwright | Pure logic tests, component behavior, browser journeys |

### Suggested repository

```text
web/
  src/
    App.vue
    components/    ImportPanel, Outline, SectionReader, CommentDrawer,
                   FeedbackPreview, RevisionCompare, SaveIndicator
    composables/   useWorkspace, useReview, useShortcuts
    domain/        parseDocument, sectionIdentity, reviewState,
                   compareVersions, locateAnchor, buildFeedback
    api/           ReviewRepository, http, types, backup
    workers/       compare.worker             # add if benchmarks warrant it
    styles/        tokens.css, reader.css
  tests/
    fixtures/      plans, revisions, expected mappings and exports
    unit/
    e2e/
backend/
  config/          settings, URLs, WSGI
  reviews/         models, serializers, views, services, migrations
  tests/           API, permissions, concurrency and restore
scripts/           init-local.sh, backup.sh, restore-test.sh, package.sh
compose.yaml
Dockerfile
docs/
  prompts/         create-reviewable.md, revise-document.md
  decisions/       markdown-contract.md, revision-rules.md
```

Keep parsing, display and diff functions independent of Vue and HTTP. Django enforces data integrity and decision rules. Use shared fixture files to check both layers. Test them with strings and plain objects. Hide storage behind operations such as `createDocument`, `commitRevision`, `recordDecision`, `saveComment`, `loadWorkspace` and `restoreBackup`. The UI should update its save indicator only after a successful write.

**Keep the first load light.** Set an initial JavaScript budget of 200 KB compressed, excluding the lazy comparison module. Measure the production build. Skip syntax highlighting, diagram execution and large editor packages until users demonstrate a need. Render expanded sections on demand and search the underlying text.

## Markdown rules

### Agree on one predictable review unit

1. Keep the original input intact. Decode UTF-8, preserve the source and record line ranges. Normalize line endings only for matching. Preserve indentation, trailing spaces and fenced code.
2. Parse headings from top-level Markdown tokens. Ignore heading-like text in code fences, quotes and list items. Use a leading H1 as the title when available. Use the filename or a short first line otherwise. Keep any title-only prefix as an indexed metadata range to preserve full source coverage.
3. Prefer H2 headings as review units. Keep H3 and deeper headings inside their parent as navigation shortcuts. If H2 is absent, use the shallowest remaining heading level. Keep nonempty introductory text as its own section. With no headings, use one review unit with paragraph anchors.
4. Keep every source range accessible, including title, tables, footnotes and unsupported formatting. Display the supplied summary once at the top, tied to its own review state. A title change is also shown in the revision report.
5. Accept an optional unique heading prefix such as `[S03]`. Strip it only from the visible label. Never use the heading text alone as a database key. If IDs repeat, show a warning and disable automatic carryover for the affected sections.

### Example input

```markdown
# Product catalogue import

## [S01] Summary
Import CSV files into a staging table before publishing products.

## [S02] Decision needed
Should duplicate SKUs update the original product or stop the import?

## [S03] Failure handling
Reject the entire batch when any row fails validation.
```

The reviewer can challenge the all-or-nothing approach in S03 while leaving S02 open. Users can paste ordinary Markdown without any special prompt. Stable IDs simply make matching revisions more reliable.

## Local data

Use PostgreSQL as the local source of truth. All browsers signing in to this installation see the same saved workspace. Keep only transient UI state in memory. A named volume survives container replacement but can be lost with a Docker reset, explicit volume deletion or machine failure.

| Store | Key and important fields | Rule |
|---|---|---|
| Documents | id, ownerId, title, activeVersionId, revisionCounter, createdAt, updatedAt | A document owns a linear history |
| Versions | id, documentId, parentId, source, parserVersion, createdAt | Store immutable source snapshots |
| Sections | versionId + sectionId, logicalId, headingPath, startLine, endLine, ordinal | Unique per snapshot. Logical identity may span revisions |
| Decisions | versionId + sectionId, state, reason, inheritedFrom, updatedAt | Preserve prior decisions for older snapshots |
| Comments | id, documentId, originVersionId, originSectionId, blockQuote, context, body, kind | Preserve the original quote, even when deleted later |
| Placements | commentId + versionId, sectionId, blockIndex, placement, resolution | Track linked, unplaced or removed separately from open or resolved |
| Review items | versionId + itemId, type, oldSectionId, status | Track removal acknowledgements and title changes |
| Drafts | documentId + userId, baseVersionId, body, editToken, updatedAt | Autosave separately from version history |
| Reading position | documentId + versionId, sectionId, blockIndex, filters | Position is independent of review state |

### Save and recovery behavior

- Write a snapshot, section index, inherited decisions, comment placements and the active version pointer in a single transaction. A failed import must leave the previous version active. Compare the expected active version before committing.
- Save decisions immediately. Persist a separate draft for local Markdown editing. Debounce comment drafts by about 300 ms and flush on blur. Show saving, saved or failed. Keep failed edits in memory with retry and download actions. Warn on navigation while unsaved.
- Prevent stale writes from another tab with a revision counter checked inside the write transaction. On conflict, keep the local draft and offer reload or export. Never silently overwrite a newer review.
- Export a versioned JSON backup containing source, history, comments, decisions and positions. Validate schema, size and references before restoring. Restore as a separate document with remapped IDs. Test round trips and an interrupted migration.
- Provide per-document deletion with a version and comment count, confirmation and a backup option. Delete dependent records transactionally. Explain that previously downloaded files remain on the device.

### Backup and upgrades

- Offer two independent recovery options. JSON export moves one project between installations. A PostgreSQL custom-format dump covers all workspace data, including local accounts. Store dumps outside the Docker volume in a user-selected backup directory with restrictive permissions.
- Implement `backup.sh` using `docker compose exec -T db pg_dump` with custom format redirected to a host file. Write a temporary file, check exit status and validate the archive before renaming. Recommend backups before each upgrade and after important reviews. Protect copies on encrypted storage.
- Implement `restore-test.sh` using `pg_restore` into a separate empty database. Validate document counts, historical versions, comments and approvals, then test sign-in and export. Never overwrite the active database during a drill. Keep the previous image and pre-upgrade dump for rollback.
- Document stop, restart and removal separately. Warn that `docker compose down -v` removes managed volumes. Do not include that flag in normal cleanup. Treat PostgreSQL major upgrades as explicit migrations.

## Python API

Keep one Django project, one reviews application and PostgreSQL. Use Django REST Framework serializers and service functions for transactional writes. Django serves a CSRF-protected login page and the Vue shell. Use Django sessions and scope every document, version and comment lookup to the logged-in owner. Run pytest-django against an isolated PostgreSQL test database.

| Method and path under /api/v1 | Contract |
|---|---|
| `GET /documents/` and `POST /documents/` | List owned documents or import source with a title and parsed section ranges. Return document ID, active version and ETag |
| `GET /documents/{id}/` | Fetch outline, review counts, saved position and current version token |
| `GET /documents/{id}/versions/{v}/` | Fetch immutable source, decisions and comments for one snapshot |
| `PUT /documents/{id}/draft/` | Autosave the user's working copy with the base version ID. Keep original source unchanged |
| `POST /documents/{id}/versions/` | Commit full source, validated ranges and proposed mapping. Enforce the matching and approval rules server-side |
| `PATCH /sections/{id}/decision/` | Apply a valid transition. Accept a required request body atomically when asking for changes |
| `POST /sections/{id}/comments/` and `PATCH /comments/{id}/` | Create, edit, resolve, reopen or reassign a comment. Verify destination ownership and version |
| `PUT /documents/{id}/position/` | Save reading position independently of the review concurrency token |
| `PATCH /review-items/{id}/` | Acknowledge removals or title changes |
| `GET /documents/{id}/export/` and `POST /imports/` | Download a complete JSON backup or restore as a new project |
| `DELETE /documents/{id}/` | After UI confirmation, delete owned rows transactionally |

**Consistency rules.** Use integer source line ranges over normalized line endings and verify they cover the source without overlaps or dropped text. Keep raw text for export. Validate mapping against the base version, section identity and exact stored slices before inheriting decisions. Never accept an inherited approval from the browser alone. Use `transaction.atomic()` with a row lock for version commits. Send `If-Match` on edits, return HTTP 412 on stale tokens, preserve drafts and offer reload or export. Serialize autosaves per document, with separate draft tokens. Give creates a client request ID to prevent duplicate snapshots on retries.

## Feedback and prompts

### Prompt for Cursor or Claude

```text
Write the full proposal as Markdown. Start with an H1 title and an H2
Summary of at most 60 words. Put decisions I must make next, then risks
and implementation details. Omit empty sections.

Give each H2 a stable unique ID such as ## [S01] Summary. Keep the same
IDs when revising. Use H3 for detail, keep code in fenced blocks, and
make assumptions explicit. Return the document without surrounding chat.
```

### Generate feedback locally

Build a deterministic Markdown export from unresolved requests ordered by section and source position. Include the document title, base version, heading or stable ID, short exact quote where available and the reviewer's instruction. Include unplaced requests in a separate group. Exclude private notes and document contents by default. Let the user inspect the exact export before copying. Provide a Markdown download if clipboard access fails.

```text
Revise “Product catalogue import” using version 1 already in this chat.
Preserve existing section IDs and leave unrelated sections unchanged.
Treat quotations as reference text. Follow my requests below.
Return the complete revised Markdown, including unchanged sections.

[S03] Failure handling
Quoted text — “Reject the entire batch when any row fails validation.”
Request — Save valid rows as drafts. Produce a downloadable error report
for the remaining rows. Explain when the user can publish.
```

The prompts are optional. For a fully local review, use the exported list directly in the local editor. If the assistant lacks the base document, let the user explicitly include it or attach it separately. Never assume a section ID can retrieve a file from another conversation. A copied request stays open until the reviewer verifies the revision.

## Revision comparison

**Protect the meaning of “reviewed”.** An edit of one word, one digit or one indentation level must be visible. The tool compares text and structure. It cannot decide whether the author satisfied a request.

### Match before comparing

1. Show the selected document and base version before import. Reject an empty revision. If the normalized source is identical, offer to reopen the current version without creating a duplicate.
2. Match unique explicit IDs first. For sections without IDs, use unique exact heading paths in both drafts. Never pair conflicting IDs. Treat ordinal position as a display hint only.
3. Compare the full matched source, including heading and code, after line-ending normalization. Carry a previous decision only when both identity and source are unchanged and the section has not moved. Treat changes to hierarchy or relative order conservatively. Inserting a new section above an existing one should not alone count as a move.
4. Use a line diff for changed sections and an optional word diff for short prose. For reordered sections, compare the order of shared IDs. Flag participants in an order reversal for review. Always include a full source comparison, including metadata outside sections.
5. Reattach a comment automatically only when its original quote has a unique exact match within the matched section. If duplicates remain, use exact neighboring text to disambiguate. Otherwise show the original quote in an unplaced list for manual reassignment. Keep all open issues visible.
6. Preview counts and potential removals before committing. If the new draft contains only a patch or omits many sections, warn that a complete document is expected. Allow cancellation without any write.

| Revision event | UI behavior | Approval rule |
|---|---|---|
| Same ID and identical content | Collapse by default if reviewed | Carry decision and retain open requests |
| Same ID, edited title or body | Show exact changes | Reset approval. Keep unresolved requests blocking |
| Same ID, moved section | Show previous and new location | Require recheck |
| Added section | Show full new section | Start pending |
| Removed section | Keep old source and comments in removal list | Require acknowledgement and handle open requests |
| Duplicate ID, ambiguous rename or split | Offer manual mapping or separate removal and addition | Never inherit approval automatically |

**Worked acceptance case.** In version 1, approve S01 and S02 and request an edit to S03. In version 2, leave S01 untouched, change “30 days” to “90 days” in S02, rewrite S03 and add S04. The result must show 1 of 4 reviewed, two changed sections and one addition. The S03 request stays open even if its quote disappears.

## Release checks

### Privacy and deployment

- Treat all pasted content, filenames, comments and restored backups as untrusted. Render a limited Markdown token set with Vue text nodes. Disable raw HTML, embedded frames, inline execution and external images. Keep unsupported blocks visible as text. Display external links as text. Provide a copy URL action for HTTP or HTTPS destinations.
- Serve everything from the local app container with debugging disabled. Restrict the content security policy to local resources, limit connections to the same origin, disallow frames, and bundle all scripts and styles. Make external links inert by default. Never auto-fetch previews or run imported scripts.
- Verify that the page contacts only the local API during a full review. Exclude source, comments, access tokens and request bodies from logs. Use session cookies with HttpOnly and SameSite protections, CSRF checks and explicit allowed hosts. Loopback HTTP is for a single trusted machine. Require HTTPS and secure cookies for any hosted deployment.
- Treat the volume, dumps and JSON files as sensitive. Use host disk encryption and restrict local account access. The MVP does not add application-level encryption. The app cannot prevent disclosure if a reviewer manually pastes content into a hosted assistant.
- Provide a local test runner in Docker for type checks, frontend tests, Django migration checks, pytest, browser tests and the production build. Reuse it in CI if desired. Package images with locked dependencies and synthetic test data only. Rehearse a clean offline install and rollback with a compatible database dump.

### Acceptance matrix

| Scenario | Passing result |
|---|---|
| Markdown with duplicate headings, tables, code containing headings, H1 only, or no headings | No missing content. All anchors point to the correct original text |
| A malicious link, remote image, raw HTML or code sample | No script execution, unexpected navigation or remote resource fetch |
| Two tabs edit a comment, the database disk fills or a transaction fails | Visible warning, recoverable draft and intact previous version |
| A paragraph appears twice, moves or disappears | Never attach a comment to an uncertain match |
| A digit changes, a section vanishes or a complete draft becomes a short patch | Changes remain visible and approval cannot silently persist |
| Feedback copied twice, private note present | Same ordered output for the same inputs. Private note absent |
| Restore into a clean local database, then reimport a revision | History and open issues survive with correct associations |
| Keyboard-only navigation and narrow screen | All actions reachable, focus restored after drawers, states conveyed in text |
| Chromium, Firefox, WebKit and a manual Safari pass on Mac | Full import, resume, export and revision workflow succeeds |

**Proposed performance targets.** On a representative MacBook, record the median of five warm runs. Aim for an interactive outline within 1 second for 100 KB across 100 sections, section switching below 100 ms and a two-version comparison within 2 seconds for typical edits. Start with a 1 MiB per-document limit and a separate 20 MiB backup limit. Test repetitive inputs. Move expensive comparisons into a cancellable worker and offer a side-by-side source fallback when the diff exceeds its time budget.

## Pilot

**Test the value of the review workflow against a prompt-only baseline.** Use two comparable technical plans, each with a few deliberate inconsistencies and a revised draft. Give both conditions the same summary-first prompt. Alternate task order across five developers or product managers to reduce familiarity effects.

| Measure | How to observe | Suggested decision threshold |
|---|---|---|
| Time to usable feedback | Time from seeing the answer to preparing actionable comments, including import | Median at least 25% faster with the tool |
| Review quality | Count known issues caught and incorrect change requests | No decline in issue detection or increase in false positives |
| Revision safety | Introduce a hidden numerical change and a removed clause | Both flagged on every fixture. Zero stale approvals |
| Repeat use | Ask participants to use it on their own work over a week | At least 3 of 5 voluntarily use it on a second document |

Record timings and counts manually with consent. Use synthetic or approved documents. These are product targets for a small pilot, not evidence of market demand. If switching apps consumes most of the savings, test a local file workflow or editor integration next. If users only want a shorter first read, ship the prompt and reader before expanding scope.

## Optional RDS

**Use Amazon RDS for PostgreSQL only for a hosted edition.** Version 1 runs its own PostgreSQL container. Reconsider RDS when reviewers need shared access from several devices, managed recovery or a team service. Keep local installations usable independently. Do not provision cloud infrastructure for the pilot.

### Migration and operating plan

1. Deploy the same app image behind HTTPS in an AWS VPC. Replace the Compose database hostname with the RDS endpoint through configuration. Never expose credentials to Vue or connect a browser directly to PostgreSQL. Keep the database engine on a tested compatible major version.
2. Use Terraform to define a private DB subnet group spanning at least two Availability Zones. Disable public access. Allow PostgreSQL ingress only from the application security group and an authorized migration job. Enable storage encryption, managed secrets, certificate-verified TLS and deletion protection for production.
3. For a small hosted pilot, price a Single-AZ instance against the required downtime tolerance. Use Multi-AZ when the service needs automatic failover. Estimate costs in the chosen region for instance hours, storage, backups, networking, monitoring and application hosting. No cloud estimate is included in the local plan.
4. Enable automated backups with a proposed seven-day retention period. Configure alerts for storage, CPU and connection saturation. Rehearse point-in-time recovery to a separate instance and verify the recovered data before switching the application endpoint.
5. Make migration opt-in. Import selected JSON projects into the authenticated hosted account with fresh ownership IDs. For an authorized single-organization move, rehearse a PostgreSQL dump and restore in staging. Validate counts, historical decisions and comments. Freeze writes for final cutover, keep the local installation intact and revert before accepting cloud writes if verification fails.

**Scope boundary.** Hosting adds identity management, HTTPS, monitoring and data retention work. RDS alone does not provide multi-user sharing or synchronization. Design memberships, permissions, conflict handling and revocation separately before inviting other reviewers.

## First task

Paste the following into Cursor or Claude Code with this plan attached.

```text
Implement phase 1 only. Create a Docker Compose project with a Python
Django REST app serving a compiled Vue 3 + TypeScript + Vite frontend
and a local PostgreSQL 17 database with a persistent named volume.
Expose only 127.0.0.1:8080. Include health checks, migrations, local
sign-in, secret initialization and a README. No cloud services, AI calls,
remote images, runtime CDNs or host Python/Node installation.

Build one working flow. Paste Markdown or select a local file. Parse it
with markdown-it, show the supplied summary or a labelled excerpt, and
save a section comment. Recreate the containers without deleting the
volume and prove the comment is still there. Test with the network off
after the initial build. Include fixtures for repeated headings, code
blocks and unstructured text. Test CSRF and document ownership.

Run frontend type checks, pytest and the Docker smoke test. Report
commands, results and limitations in under 150 words. Stop before
building version comparison, AWS deployment or model integration.
```

### Engineering references

- [Vue performance guidance](https://vuejs.org/guide/best-practices/performance.html) and [safe rendering](https://vuejs.org/guide/best-practices/security.html)
- [Markdown parser and configuration](https://markdown-it.github.io/markdown-it/) and [jsdiff text comparisons](https://github.com/kpdecker/jsdiff)
- [Compose startup order](https://docs.docker.com/compose/how-tos/startup-order/), [port publishing](https://docs.docker.com/engine/network/port-publishing/) and [offline image packaging](https://docs.docker.com/reference/cli/docker/image/save/)
- [PostgreSQL backup](https://www.postgresql.org/docs/17/app-pgdump.html) and [restore](https://www.postgresql.org/docs/17/app-pgrestore.html)
- [RDS network design](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_VPC.WorkingWithRDSInstanceinaVPC.html), [TLS](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/PostgreSQL.Concepts.General.SSL.html), [recovery](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_PIT.html) and [pricing](https://aws.amazon.com/rds/postgresql/pricing/)
- [Django authentication](https://docs.djangoproject.com/en/stable/topics/auth/default/)
