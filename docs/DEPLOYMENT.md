# Deployment checklist

Keep auto-deploy off until the school approves a release. Use a separate staging project for rehearsal.

## 1. Prepare Supabase

- [ ] Back up PostgreSQL and the private media disk separately. Confirm a restore path before making schema changes.
- [ ] Choose a dedicated PostgreSQL database and a school-controlled database role with the necessary schema privileges. Copy the **Session pooler** connection details from the project's Connect dialog. Use the [Supabase connection guide](https://supabase.com/docs/guides/database/connecting-to-postgres) to check the exact host, user and port.
- [ ] Restrict access to the Django tables, including accounts, sessions and notifications. If unused, disable the Supabase Data API. Otherwise isolate Django tables from exposed schemas or explicitly restrict grants and policies. Verify anonymous and client roles cannot query them. See [Supabase API security](https://supabase.com/docs/guides/api/securing-your-api).
- [ ] Review existing role assignments, direct permissions, group membership and guardian-link requests. Legacy `User_linked_students` rows are preserved but do not authorize guardian access; verify new relationships through the school-record workflow. Before applying other constraints, check report data for unknown values. Reconcile discrepancies with an authorized school reviewer. Do not delete records or invent statuses.

For an existing reports table, this read-only query counts invalid combinations without returning student information.

```sql
SELECT emergency_type, status, count(*)
FROM incident_reports_report
WHERE emergency_type NOT IN ('medical', 'fire', 'natural_disaster', 'security', 'other')
   OR status NOT IN ('pending', 'responding', 'resolved')
GROUP BY emergency_type, status;
```

## 2. Configure the Render web service

- [ ] Connect the reviewed repository and branch to a **Python web service**. Use the repository root containing `manage.py`. Set manual deployments. Choose a plan with a persistent disk and pre-deploy commands. Review the [Render Django guide](https://render.com/docs/deploy-django) and [deployment phases](https://render.com/docs/deploys).
- [ ] Attach a private persistent disk at `/var/data`. Set the storage path below. Only the running instance writes uploads. Keep this outside the source and static directories. Verify capacity and backup access. A Render disk limits scaling to one instance. For multiple instances migrate the files to authenticated private object storage first. See [Render disks](https://render.com/docs/disks).
- [ ] Set the following environment variables in Render. Replace the placeholder hostname with the exact assigned service hostname. For multiple trusted hosts, use comma-separated values. No secrets belong in Git, command arguments, screenshots or build output.

| Variable | Value |
|---|---|
| `PYTHON_VERSION` | `3.13.17` to match the local interpreter, or another tested 3.13 patch per [Render Python versions](https://render.com/docs/python-version) |
| `DJANGO_ENV` | `production` |
| `DJANGO_DEBUG` | `False`. Forced off in production |
| `DJANGO_SECRET_KEY` | Generate a unique high-entropy value of at least 50 characters using the dashboard or a password manager |
| `DJANGO_ALLOWED_HOSTS` | Optional additional domains, e.g. `school.example` |
| `CSRF_TRUSTED_ORIGINS` | Optional matching origins, e.g. `https://school.example` |
| `DB_BACKEND` | `postgresql` |
| `DB_NAME` | Database name from Connect, usually `postgres` |
| `DB_HOST` | Session pooler hostname, without protocol |
| `DB_PORT` | Session pooler port, typically `5432` |
| `DB_USER` | Complete pooler username from Connect |
| `DB_PASSWORD` | Database password from private secret storage |
| `DB_SSLMODE` | `require` at minimum. Prefer `verify-full` with the appropriate CA configured |
| `PRIVATE_MEDIA_ROOT` | `/var/data/schoolaid` on the attached disk |

Render supplies `PORT` and `RENDER`. Do not set `DJANGO_SETTINGS_MODULE` to test settings. Keep the service behind a trusted TLS proxy that sets and sanitizes `X-Forwarded-Proto`. Verify no direct client route can spoof the header. See [Django proxy settings](https://docs.djangoproject.com/en/6.0/ref/settings/#secure-proxy-ssl-header).

SchoolAid adds the exact [Render hostname](https://render.com/docs/environment-variables) from `RENDER_EXTERNAL_HOSTNAME` and its HTTPS origin automatically. Set both domain variables explicitly if this value is unavailable. Render ignores the local .env file in this configuration.

## 3. Release with approval

- [ ] Use these commands in Render, each in its own field. Keep the database migration out of the build command. Review `python manage.py migrate --plan` against the intended staging database first.

| Phase | Command |
|---|---|
| Build | `python -m pip install -r requirements.txt && python manage.py collectstatic --noinput && python manage.py check --deploy` |
| Pre-deploy | `python manage.py migrate --noinput` |
| Start | `gunicorn config.wsgi:application --bind 0.0.0.0:$PORT --workers 2 --timeout 60` |

- [ ] Check that [WhiteNoise](https://whitenoise.readthedocs.io/en/stable/django.html) produced hashed assets and the static manifest. Do not expose the media directory through a public static route. Review [Django's deployment checklist](https://docs.djangoproject.com/en/6.0/howto/deployment/checklist/).
- [ ] Review Django warnings W005 and W021. HSTS lasts one year for this hostname. Subdomain enforcement and preload remain off pending domain-owner review. Do not opt in solely to silence warnings.
- [ ] Start the approved deployment. With a new database only, create the first administrator in a private Render shell using `python manage.py createsuperuser`. Retain existing approved accounts on upgrades.
- [ ] Move any existing private photos through a secure transfer, preserving paths relative to the media root. Verify an owner can read a photo after restart and another account cannot. Restrict operator access to backups.

## 4. Verify and recover

- [ ] In staging, complete the [workflow demonstration](DEMO.md). Verify HTTPS redirects, secure cookies, CSRF, 30-minute inactivity expiry, static files, sign-in throttling, access revocation and generic errors. Confirm the school has verified directory entries. Check that requests, error logs and monitoring do not expose form data or medical details.
- [ ] Run `python manage.py showmigrations` and `python manage.py check --deploy` in the approved service shell. Confirm the intended PostgreSQL target without logging credentials. Use only approved read-only smoke checks in production.
- [ ] Monitor login failures and adjust limits for shared proxies under school change control. Arrange routine `python manage.py clearsessions` maintenance and a school retention policy for reports, notices, superseded photos and backups.
- [ ] If a release fails, stop rollout. Preserve current records and identify the last application version compatible with the schema. Roll back code only when compatible. Restore from a verified backup only with owner approval and reconciliation of subsequent data. Avoid destructive migration reversals.
