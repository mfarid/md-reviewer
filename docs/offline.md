# MD Reviewer offline installation

Use the **arm64** archive on Apple Silicon or **amd64** on Intel. Start Docker Desktop with Linux containers, Compose v2.24.4 or newer, and local disk space for two images, data and backups. The Mac shell supplies tar, OpenSSL and shasum. Install Docker Desktop before going offline. MD Reviewer requires no account outside this machine.

## First install

Check the archive against its separately trusted checksum before extracting. Use the downloaded filename in place of the example below. Choose a permanent local folder on encrypted storage.

```sh
archive=mdreader-1.1.0-arm64.tar.gz
shasum -a 256 -c "$archive.sha256" &&
tar -xzf "$archive" &&
cd "${archive%.tar.gz}" &&
./install.sh &&
docker compose exec app python manage.py create_local_user
```

The installer verifies the files, loads both images with `docker image load -i review-images.tar`, checks their IDs, creates private secrets once and starts the two services. Keep the entire folder including its hidden .env file. The default Docker project is mdreader and its data volume is mdreader_data. Use one installation per machine on port 8080.

Open [MD Reviewer](http://127.0.0.1:8080) on this Mac. Sign in and try the example or choose a UTF-8 file. Use `## Heading` for review sections. Choose **Save comment**, then **Preview feedback** to copy open requests or download Markdown. Private notes stay out of feedback. Choose **Add revision** to edit a copy and preview changes. **History & backup** downloads one document with its versions, drafts and private notes. **Restore JSON as new document** keeps the original.

Stop with `docker compose stop`. Resume with `docker compose up --no-build --pull never --wait`. Check status with `docker compose ps`. Never remove the data volume. Keep the app on loopback and use a trusted local account. Data files contain readable text. Nothing is sent automatically.

Sign-in is required by default. To open an existing reviewer's workspace directly, set `MDREADER_LOCAL_USER` in `.env` to their username and run `docker compose up --no-build --pull never --wait`. Anyone who can reach the app can then access that workspace, so keep the port bound to loopback. Clear the setting and rerun the command to restore sign-in.

## Backup and upgrade within PostgreSQL 17

1. Finish saves in all tabs, close them and keep the old installation, images and .env. From the old folder run `docker compose stop app` to pause writes and `./scripts/backup.sh ../private-backups`. Keep the printed dump path. Run `./scripts/restore-test.sh /absolute/path/to/file.dump` with the old image. Use only trusted dumps.
2. Verify and extract the new archive in a separate folder. Copy the old .env into it with permissions 600. Preserve the original project name. In the new folder run `shasum -a 256 -c SHA256SUMS && docker image load -i review-images.tar` and the same restore test with the new images. It uses a fresh temporary volume, checks migration, login, counts and export, then removes the temporary data.
3. If both tests pass, run `docker compose down` in the old directory without any volume flags. Run `./install.sh` in the new directory. Sign in and verify an existing document and its feedback before resuming work. Keep the dump and previous version together.

## Recovery or rollback

Stop the current project with `docker compose stop`. Preserve its volume and any newer work. From the matching previous folder with its original .env and images, choose a **new** project name. Restoring recovers data through the dump time. Use the same exported name for subsequent commands, including backups. Never point an older app at an upgraded database.

```sh
export COMPOSE_PROJECT_NAME=mdreader-recovered-$(openssl rand -hex 8)
docker compose up --no-build --pull never --wait db &&
docker compose exec -T db pg_restore -U bootstrap -d mdreader --single-transaction --exit-on-error < /absolute/path/to/file.dump &&
docker compose up --no-build --pull never --wait
```

Verify sign-in, versions, comments and export. Keep the recovery name with the installation. Use `./scripts/smoke.sh` for an independent loopback and restart test on disposable data. Major database upgrades require a separate migration plan.
