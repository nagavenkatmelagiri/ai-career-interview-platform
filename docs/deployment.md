# Running the Docker version

`docker-compose.production.yml` runs the website, server, worker, PostgreSQL and Redis in containers. It has its own database and volumes and shares nothing with the development setup. It is not public: the website opens only on this computer.

```text
browser -> web (nginx: website, /api) -> server (Django) -> db, redis
                                         worker (Celery: resumes, jobs) -> db, redis
                                         interview-worker (Celery) -> db, redis, Ollama
nightly-backup -> db, uploads -> backups/
watch -> web, both workers, Ollama, backups/, free disk space -> email to you
```

The containers run without root and cannot change their own files. `db` and `redis` have no way in from outside.

## Start

```powershell
Copy-Item .env.production.example .env.production   # then fill in the secrets
docker compose -f docker-compose.production.yml --env-file .env.production up -d --build
```

For a trial without a certificate, set `HTTPS=False` and `NUM_PROXIES=1`, and leave the `EMAIL_` lines empty. Open `http://localhost:8080`. Emails are then printed in the worker's log (`docker compose ... logs worker`) instead of being sent. The first build downloads about 1 GB. The `prepare` container then checks the settings, updates the database and loads the skill list and the practice questions. The server and both workers wait for it.

Only an administrator can add jobs and practice questions. Create that account once, with the email address in small letters for both the username and the email:

```powershell
docker compose -f docker-compose.production.yml --env-file .env.production exec server python manage.py createsuperuser
```

Interviews need Ollama. If it cannot be reached, everything else works and interviews show an error with a retry button. Docker Desktop reaches Ollama on the same computer at `host.docker.internal`. On a Linux server, Ollama must also listen on Docker's private address; do not open it to the internet.

On a server without a graphics card, use the smaller model and allow more time for each reply. Run `ollama pull qwen3:4b-instruct`, then set these in `.env.production`:

```text
OLLAMA_MODEL=qwen3:4b-instruct
OLLAMA_TIMEOUT=180
```

The other time limits of an interview follow from `OLLAMA_TIMEOUT`. Measure a few replies on the server and set it to about three times the slowest one.

`docker compose -f docker-compose.production.yml --env-file .env.production down` stops everything and keeps the data. **Adding `-v` erases the database and all resumes.**

## Backups

Backups are encrypted with a key pair. The server needs only the public key, which can lock a backup but not open it. Make the pair once, on your own computer:

```powershell
docker compose -f docker-compose.production.yml --env-file .env.production run --rm make-backup-key
```

This writes two files to `backup-key/`, which Git ignores:

- `public.asc` goes to the same folder on the server.
- `private.asc` opens every backup. Keep it in two safe places, such as a password manager and a USB stick, and **never on the server**. Without it nobody can open a backup, not even you.

The `nightly-backup` container then saves the database and uploads in `backups/` every day at `BACKUP_HOUR` (UTC) and deletes backups older than `BACKUP_DAYS`. The first backup follows at once. If the server was off or a backup failed, it tries again within ten minutes. An old backup is deleted only after a new one has succeeded. `docker compose ... ps` shows the container as unhealthy when there is no backup from the last 26 hours, and `logs nightly-backup` says why. `watch` also [sends you an email](#alerts). To save one at any other time:

```powershell
docker compose -f docker-compose.production.yml --env-file .env.production run --rm backup
```

**Copy the folders in `backups/` to another device as well**, because a lost server takes its backups with it. Delete those copies after the same number of days: the privacy page promises it. Keep a copy of `.env.production` too, in your password manager.

To check a backup without changing anything, put `private.asc` in `backup-key/` and name the backup. Without the key this checks only that the files are undamaged:

```powershell
docker compose -f docker-compose.production.yml --env-file .env.production run --rm restore 2026-01-31-120000
```

To put it back, which replaces the current data, stop the app first and add `--replace`:

```powershell
docker compose -f docker-compose.production.yml --env-file .env.production stop server worker interview-worker nightly-backup
docker compose -f docker-compose.production.yml --env-file .env.production run --rm restore 2026-01-31-120000 --replace
docker compose -f docker-compose.production.yml --env-file .env.production up -d
```

On a server, remove `private.asc` again afterwards. A restored backup also brings back accounts and resumes that people deleted after it was made, so delete those again.

## Alerts

Set `ALERT_EMAIL` in `.env.production` to your own address, together with the `EMAIL_` lines. You then get an email when:

- **The server or a worker has an unexpected error.** The email names the error and the line of code. It leaves out the error's own words, which can contain personal data; the log has them (`docker compose ... logs server worker interview-worker`). The same error is sent once an hour, and all errors together at most 10 times an hour.
- **A part stops working.** The `watch` container looks every five minutes at the website, the database, Redis, both workers, Ollama, the age of the newest backup (26 hours) and the disk (less than 10% free). It writes after two failed checks in a row, once a day while the problem lasts, and when the part works again.

Without `ALERT_EMAIL` the same problems appear only in the logs. To test the mail settings:

```powershell
docker compose -f docker-compose.production.yml --env-file .env.production exec server python manage.py sendtestemail you@example.com
```

Nothing on the server can report that the whole server, its internet connection or the mail service is down. Use a free uptime service for that, and let it open `https://your-site/api/health/` every few minutes.

## Before going public

1. Put a proxy with a certificate in front of the website. It must set `X-Forwarded-Proto` and `X-Forwarded-For` itself. Keep `HTTPS=True` and `NUM_PROXIES=2`.
2. Set `ALLOWED_HOSTS` to the real name.
3. Set `SITE_URL` to the site's `https://` address, and the `EMAIL_` lines to those of a mail service. Without them the server does not start, because people could neither confirm their address nor replace a forgotten password. Port 587 or 465 is always encrypted. Register once yourself and check that the email arrives and is not marked as spam.
4. Read the privacy page and the terms (`frontend/src/pages/PrivacyPage.tsx` and `TermsPage.tsx`) and correct what does not fit your site. Set `SITE_OWNER` and `CONTACT_EMAIL`, which both pages show publicly, then build again. The privacy page promises that the AI model runs on your own server, so change it if `OLLAMA_BASE_URL` points to somebody else's.
5. Decide who may register (`ALLOW_REGISTRATION`), and read the [known risks](security.md#known-risks).
6. Put the public backup key on the server, check that `nightly-backup` is healthy, try a restore on your own computer, and copy backups to another device regularly.
7. Set `ALERT_EMAIL`, send yourself a test email, and add the site to an outside uptime service. See [Alerts](#alerts).
8. Raise `HSTS_SECONDS` once HTTPS works for good.

## Change the development database password

With the server and worker stopped, open a prompt in the database and enter a new password when asked. Then put the same password in `.env` and in `DATABASE_URL` in `backend/.env`.

```powershell
docker exec -it career-postgres psql -U careerai_user -d careerai_db -c "\password"
```
