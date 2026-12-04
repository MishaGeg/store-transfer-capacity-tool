# Runbook

[Project overview](../README.md) · [Backup and restore](backup-and-restore.md)

What to check when a production alert fires. Commands run in `bash` on the EC2
server, opened through Session Manager as `ssm-user`.

## Backup check is down

The nightly backup ([infra/backup.sh](../infra/backup.sh)) runs at 22:00 UTC
from `project1-backup.timer` and pings Healthchecks.io when it finishes.

Start by reading tonight's run:

```bash
sudo journalctl -t project1-backup --since "1 day ago"
```

> [!NOTE]
> `sudo` is required: without it the system journal looks empty, which is easy
> to mistake for "the job did not run". Filter with `-t`, not `-u`: the AWS CLI is a
> Snap and logs under its own unit, so `-u project1-backup.service` hides the
> `upload:` line.

A healthy run ends with an `upload:` line and `Backup finished`. Otherwise,
match what you see to one of three cases.

### A. No lines for tonight: the job never started

1. `uptime`: if the server booted after 22:00 UTC, the reboot explains the
   missed run. Run the backup by hand: `sudo systemctl start project1-backup.service`.
2. `systemctl list-timers project1-backup.timer`: the timer should be listed
   with `NEXT` at 22:00 UTC. If it is missing (`0 timers listed`), enable it with
   `sudo systemctl enable --now project1-backup.timer`. If `NEXT` is wrong,
   check `OnCalendar=` in the timer unit.

### B. Lines, but no `upload:`: the job broke partway

1. Read the last error line of the run. It usually names the failed step:
   a Docker or PostgreSQL error (`pg_dump`), a `pg_restore` error (corrupt dump),
   or an AWS error such as `AccessDenied` (upload).
2. `ls -lh ~/backups`: compare tonight's file size with earlier nights. The
   shell creates the file before `pg_dump` writes to it, so a file of 0 bytes, or much
   smaller than usual, means the dump failed. Check the database container with
   `docker compose ps` from the project folder.
3. A normal size points to the upload: read the AWS error text and check the
   server role's S3 permissions.

### C. `Backup finished`, then `ping failed`: the data is safe

The dump, its restore check, and the upload all succeeded; only the
Healthchecks.io ping failed. Confirm the new file in the S3 bucket's `daily/`
folder. A single failure can be ignored. If it fails every night, check
`PING_URL` in `/etc/project1-backup.env`.

### Healthy baseline

Recorded on 2026-12-03, before business data was loaded:

- Run time about 10 seconds; each dump 19K.
- Local dumps older than 14 days are deleted at the end of each run.
- Dump files are owned by `root` with mode `-rw-------`, so reading one needs `sudo`.
- A valid dump starts with the bytes `PGDMP`: `sudo head -c 5 <file>; echo`.

## Site check is down

The site check ([infra/check.sh](../infra/check.sh)) runs every 5 minutes from
`project1-check.timer`. It pings the Healthchecks.io check `project1-site` only
if disk use is below 80% and the public `/ready` URL answers. The alert fires
after 10 minutes without a ping.

Start by reading the last half hour:

```bash
sudo journalctl -u project1-check.service --since "30 min ago"
```

> [!NOTE]
> Here `-u` is correct: unlike the backup, the check does not use the AWS CLI,
> so no lines are logged under another unit. `sudo` is still required.

A healthy run prints `Checks passed: disk 38%, site ready` and
`Deactivated successfully`, all within one second. Otherwise, match the last
error line to one of the cases below.

For cases C to E, start in the project folder with `docker compose ps` to see
which container is down or unhealthy, then read its log with
`docker compose logs --since 30m <service>`.

### A. No lines in the last 30 minutes: the check never ran

1. `uptime`: a reboot can explain a short gap; the timer starts again after boot.
2. `systemctl list-timers project1-check.timer`: `NEXT` should be at most
   5 minutes away. If the timer is missing, enable it with
   `sudo systemctl enable --now project1-check.timer`.

### B. `Disk check failed`

1. `df -h /`: confirms how full the root disk is.
2. `docker system df`: shows how much space images, containers and volumes use.
   Old images are the usual cause; remove unused ones with
   `docker image prune`. Never prune volumes: the database lives in one.

### C. `curl: (22) ... 503`: the database or Redis

Caddy and the app are up, but `/ready` could not read the database or the
rate-limit store. Check the `db` and `redis` containers.

### D. `curl: (22) ... 502`: the app

Caddy is up but cannot reach Gunicorn. Check the `app` container.

### E. `curl: (7)`: Caddy

Nothing accepted the connection on port 443. Check the `caddy` container.

### F. `curl: (28)`: timeout

The request took longer than 10 seconds. Run `free -h`: the server has about
900 MiB of RAM plus 1 GiB of swap, so heavy swap use points to memory pressure.
Then check `docker compose ps` for restarting containers.

### G. `Checks passed`, then a failure: the site is fine

Disk and `/ready` both passed; only the Healthchecks.io ping failed. Unlike the
backup, the ping has no fallback, so the whole run is marked as failed. A single
failure can be ignored. If it repeats, check `PING_URL` in
`/etc/project1-check.env`.

### Healthy baseline

Recorded on 2026-12-03:

- Runs every 5 minutes and finishes within one second.
- Disk use 38%.
