# Deploying HireSafe

Nothing here has been deployed yet. These are the steps for you to do yourself. Prices and limits were read from the
official pages on 22 December 2026 and can change, so check them again before you pay.

## 1. Which host

| | Railway (recommended) | Vercel + Render + Neon | Hetzner server |
|---|---|---|---|
| Cost for about 1,000 checks a month | Free plan: $0, includes $5 of usage a month. Hobby: $5 a month, includes $5 of usage. | $0 on free plans; about $20 to $27 for always-on Render | From EUR 5.49 plus VAT |
| Free limits | 1 project, 3 services, 0.5 GB memory each, 0.5 GB volume, no cron jobs, no custom domain | Render 750 hours a month; Neon 1 GB and 100 compute hours | None |
| Sleep | Stays awake, because the worker is always asking for jobs. **Everything stops when the $5 is used up.** | Render sleeps after 15 minutes and takes about 1 minute to wake, so the worker sleeps too | Never |
| Backups | Volume backups daily, kept 6 days (not confirmed for Free) | Neon: 6 hours of history, 1 snapshot | 7 daily backups, paid extra |
| Work for you | Low | Medium: three accounts | High: you maintain the server |

**Why Railway:** one account runs the website, API, worker and database with our Docker images, and nothing sleeps.
Our idle memory is about 170 MB in total on the production images, which we estimate at $2 to $4 of usage a month.
That is an estimate, not a measurement on Railway: watch the Usage page in the first week.

Start on Free. Move to Hobby once students rely on the site, because Free simply stops when its credit runs out.

Sources: [plans](https://docs.railway.com/pricing/plans), [Free](https://docs.railway.com/pricing/free-plan),
[backups](https://docs.railway.com/volumes/backups), [Render](https://render.com/docs/free),
[Neon](https://neon.com/pricing), [Hetzner](https://www.hetzner.com/cloud/regular-performance/).

## 2. Before you start

1. CI is green on `main`.
2. Try the production images on your computer. This builds, tests and removes everything again:

   ```powershell
   py -3.12 scripts\e2e.py
   ```
3. Make a secret for hashing IP addresses. Keep it private; paste it only into Railway:

   ```powershell
   py -3.12 -c "import secrets; print(secrets.token_hex(32))"
   ```

**Deploy only from GitHub, never with `railway up`.** That command uploads your local folder, and
`evals/data/private/` is in it. GitHub never has those files. (`.railwayignore` lists them as a second lock.)

## 3. Railway, step by step

1. Sign up at https://railway.com and connect GitHub. Allow access to the `hiresafe` repository only.
2. **Spending limit first.** Workspace, Usage, Set Usage Limits: email alert $4, hard limit the lowest it allows.
   A hard limit switches the site off when it is reached; it does not bill you more.
3. Create an **Empty project**. Pick the region closest to India if your plan offers a choice.
4. Add **PostgreSQL** with "+ New". Leave Public Access off.
5. Add two **Empty services** named `api` and `web`.
6. For each service, Settings: set the Root Directory (`/services/api` for api, `/apps/web` for web), then connect the
   `hiresafe` repository, branch `main`. Turn on "Wait for CI" if it is offered. Railway finds the Dockerfile itself.
7. For each service, Settings, Networking: generate a domain. Use target port 8000 for api and 3000 for web.
8. Variables for **api**:

   | Name | Value |
   |---|---|
   | `ENVIRONMENT` | `production` |
   | `PORT` | `8000` |
   | `DATABASE_URL` | `${{Postgres.DATABASE_URL}}` |
   | `CORS_ORIGINS` | `https://${{web.RAILWAY_PUBLIC_DOMAIN}}` |
   | `RATE_LIMIT_SECRET` | the secret from part 2 |
   | `CLIENT_IP_HEADER` | `X-Real-IP` |
   | `TRUSTED_PROXY_CIDRS` | `100.64.0.0/10` (a guess, confirmed in part 4) |
   | `RUN_WORKER_IN_API` | `true` |
   | `MIGRATE_ON_START` | `true` |
   | `LLM_PROVIDER` | `fake` |
   | `LLM_DAILY_CAP_USD` | `0.25` |

9. Variables for **web** (used while building, so redeploy the website after changing them):

   | Name | Value |
   |---|---|
   | `PORT` | `3000` |
   | `NEXT_PUBLIC_API_URL` | `https://${{api.RAILWAY_PUBLIC_DOMAIN}}` |
   | `NEXT_PUBLIC_LLM_PROVIDER` | `fake` |

10. Health checks (Settings, Deploy): `/ready` for api, `/` for web. Keep 1 replica each. Keep Serverless off.
11. Click Deploy. The API stops at once with a clear message if a setting is unsafe, for example a missing secret.

If you later run the worker as its own service (Hobby): use the same image and variables, start command
`procrastinate --app=app.jobs.app.app worker`, and set `RUN_WORKER_IN_API=false` on the API.

## 4. Check it

Wait two minutes, then run this with your two addresses:

```powershell
py -3.12 scripts\check_deploy.py https://YOUR-WEBSITE https://YOUR-API --expect-proxy
```

You can also open `/status` on the website at any time. It shows the database, worker, last clean-up and today's
number of checks, and no personal data.

**The visitor's IP address.** Railway documents that its proxy sets `X-Real-IP`, but not which addresses the proxy
connects from, so this must be confirmed now:

- "visitor IP comes from the hosting proxy" passes: done.
- It fails with `direct_connection`: open the api service's logs and find "Ignored the client IP header: it came
  from ...". Put that address's network in `TRUSTED_PROXY_CIDRS` (for example `10.0.0.0/8` for `10.x.x.x`), redeploy,
  and run the check again. **Until this is fixed all visitors share one limit of 20 checks an hour.** That is safe but
  too strict to launch.
- "fake IP headers don't avoid limits" fails: **do not launch.** Clear `CLIENT_IP_HEADER` and ask for help.

## 5. Launch checklist

- [ ] The deploy check passed, with `--expect-proxy`.
- [ ] On your own phone, using mobile data: check an example, copy the link, delete the check.
- [ ] A second person on another connection can check an offer after you have used up your limit.
- [ ] The privacy page is true for where you deployed: host, 30 days, backups for 6 days.
- [ ] You made one backup and restored it (part 6).
- [ ] The Usage page shows a spending limit, and you looked at real memory use after a day.
- [ ] You know how to roll back (part 7).

## 6. Backups

Backups hold masked reports, so treat them as private. The privacy page promises they are gone after **6 days**.

- **Railway's own backups:** open the Postgres service, Backups, and turn on the **daily** schedule only (kept 6 days).
  Don't turn on weekly or monthly ones: they are kept 27 and 89 days, which would break the promise. If your plan has
  no backups, use the script below once a day while the site is in use.
- **Your own copy:** turn on Public Access for Postgres for a moment, and copy `DATABASE_PUBLIC_URL`. Then:

  ```powershell
  $env:BACKUP_DATABASE_URL = Read-Host "Paste DATABASE_PUBLIC_URL"
  ```
  ```powershell
  py -3.12 scripts\db_backup.py backup
  ```

  The file goes to `backups/`, which git ignores. Each run deletes copies older than 6 days, so also delete the last
  ones yourself if you stop using the script. This folder is inside OneDrive on your computer, and OneDrive keeps
  deleted files in its recycle bin: move the project out of OneDrive, or exclude `backups/`, before backing up real
  data. Turn Public Access off again afterwards.

  If it says "server version mismatch", add the server's version, for example
  `--image postgres:18` directly after `db_backup.py`.

**Restore** (replaces the whole database; if it fails, nothing changes):

```powershell
py -3.12 scripts\db_backup.py restore backups\FILE.dump --yes-replace-everything
```

Then restart the api service. Expired reports are deleted again within the hour. Reports that students deleted
*after* the backup was made come back, and we can't tell which ones: we keep no list of deletions. So restore only
when data is truly lost, use the newest backup, and say so on the site if it happens.

## 7. Rolling back a bad release

1. **Look first:** `/status`, then the service's logs.
2. **Undo the release:** service, Deployments, the three dots next to the last good one, Rollback. This brings back
   its image and variables. Railway keeps old images for 24 hours on Free and 72 hours on Hobby. After that, revert
   the commit on GitHub instead, and it deploys again:

   ```powershell
   git revert COMMIT
   ```
3. Roll back `web` and `api` together if both changed.
4. **Database:** a rollback does not undo migrations. Migrations should only add things, so that the older version
   keeps working; `0004` (this release) only adds two tables. If a migration damaged data, restore a backup.
5. Run the deploy check again.

**Emergencies:** to stop all new checks, set `RATE_LIMIT_SITE_CHECKS_PER_DAY` to `0`; students then see that the daily
limit is reached. To take everything offline, remove the deployments. If a secret leaked, replace it in Railway's
Variables; changing `RATE_LIMIT_SECRET` only resets everyone's limits.
