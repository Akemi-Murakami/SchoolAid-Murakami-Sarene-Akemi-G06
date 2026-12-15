# SchoolAid

Campus emergency reporting by **Sarene Akemi Murakami** · **CSIT327-G6**

SchoolAid uses Django templates, CSS and a small JavaScript file. A student or teacher submits one report. Authorized staff review it, record their response and resolve it. Reporters can follow the same record in My reports. SchoolAid checks the in-app inbox automatically while a signed-in tab is visible. A submission does not guarantee a response.

## Shared emergency response

Run the migrations below before opening the updated site. The relationship schema is in `accounts.0005_guardian_verification` and `incident_reports.0006_guardian_verification`; `accounts.0006_guardianlinkevent_notes` adds an optional administrative-notes column. These migrations do not rewrite existing user, report, or legacy-link records. No separate worker or new dependency is required.

- Students and teachers can use **Report Emergency** for full details or **SOS Emergency** to alert responders immediately. SOS asks for a simple confirmation and does not require a report form; add an optional campus location after it is sent. Retries with the same token do not create duplicate reports. An unspecified type is recorded as Other.
- Both approved responder roles and administrators receive each new alert. Assigned teachers and verified guardians receive only cases in their scope. See [Permissions](docs/PERMISSIONS.md) for narrative access and verification.
- **Recorded** means the shared report was saved. **Received** means a new-report notice reached at least one verified responder inbox. This does not establish that someone has read it. **Respond** acknowledges the report. **Resolve** completes it. Each action records the account and time. Marking an inbox item read only changes that user's inbox.
- Visible tabs check for updates every eight seconds. Dashboards, report pages, notification lists and badges synchronize automatically. The browser retries after a connection interruption. These checks do not extend the idle timeout. Without JavaScript, navigate or reload to check for updates.
- SchoolAid has no device location tracking, SMS or emergency-service dispatch. In immediate danger contact local emergency services directly as soon as it is safe.

## Student–Guardian linking

Guardians submit Student ID, full name, and relationship type using **Link a student**. A request remains pending until a school administrator confirms it against approved records in **Student–Guardian relationships**. Matching a name or ID never grants access automatically. Students see incoming requests and can flag a relationship; a flag suspends verified access pending school review. Approved relationships control emergency notifications and are rechecked when notifications and report summaries are opened. Guardian summaries omit private medical narratives and exact room/direction details. Existing rows in the legacy account-link table are retained, but do not grant guardian access; create and verify requests through the new workflow.

## Start in VS Code on Windows

1. Install Python 3.13, VS Code and the Python extension. Use **File > Open Folder** to select the top-level folder containing `manage.py`, `config` and `requirements.txt`. Ignore the older nested copies of `manage.py`.
2. Open **Terminal > New Terminal** and select PowerShell. The following commands use the virtual environment directly and need no script execution policy changes.

```powershell
if (!(Test-Path .\venv\Scripts\python.exe)) { py -3.13 -m venv venv }
$python = ".\venv\Scripts\python.exe"
& $python -m pip install -r requirements.txt
& $python setup_local.py
& $python manage.py check --settings=config.test_settings
& $python manage.py makemigrations --check --dry-run --settings=config.test_settings
& $python manage.py test --settings=config.test_settings
& $python manage.py collectstatic --noinput --settings=config.test_settings
```

3. Choose **Python: Select Interpreter** and select `venv\Scripts\python.exe`. The setup script creates an ignored `.env` once using a random secret. It never prints or replaces a key. If an older file exists, keep your existing strong key, add `DJANGO_ENV=development`, and compare its variable names with `.env.example`. A blank key will prevent startup. Use a new generated key for a fresh local setup. Changing keys invalidates signed sessions.
4. Before migrating, confirm this terminal targets **local SQLite**. Environment variables take precedence over `.env`. Stop if the guard below throws. Back up an existing database with the server stopped. Never delete the database to resolve a migration issue.

```powershell
& $python manage.py shell -c "from django.conf import settings as s; assert not s.PRODUCTION and s.DATABASES['default']['ENGINE']=='django.db.backends.sqlite3'"
if ($LASTEXITCODE -ne 0) { throw "Check the local database settings before continuing." }
if (Test-Path .\db.sqlite3) { Copy-Item .\db.sqlite3 "db.sqlite3.$(Get-Date -Format yyyyMMddHHmmss).bak" }
& $python manage.py migrate --plan
& $python manage.py migrate
& $python manage.py check
```

5. If this is a new database, run `& $python manage.py createsuperuser` once. Use the interactive prompts for email, full name and password. Roles and the initial RTL and GLE building rows come from migrations and the post-migrate hook. No emergency reports or phone numbers are seeded.
6. Run `& $python manage.py runserver 127.0.0.1:8000` and open [SchoolAid](http://127.0.0.1:8000/login/). Use Ctrl+C to stop. WhiteNoise serves assets even with debug pages off. In a new terminal, reset `$python = ".\venv\Scripts\python.exe"`.
7. In **Student–Guardian relationships**, verify guardian requests against approved school records. Use **Verification** for teacher assignments and responder permissions. Enter verified directory details in **Emergency Contacts**. See the [demo guide](docs/DEMO.md) for a rehearsal on a separate database.

### Troubleshooting

- **Missing secret** — Run `setup_local.py` at the repository root. If an existing local file has a blank key, generate one privately with `& $python -c "import secrets; print(secrets.token_urlsafe(64), end='')" | Set-Clipboard`, paste it after `DJANGO_SECRET_KEY=` without sharing it and clear the clipboard. Use a separate production secret.
- **Missing table** — Verify the database target, then use `& $python manage.py showmigrations` and `& $python manage.py migrate`. Keep the numbered migration files. Avoid fake migration flags.
- **403 or empty inbox** — Confirm the signed-in role, current links and active permissions. A responder can open existing authorized reports even if no notification was issued before approval. Check that JavaScript is enabled for automatic updates.
- **429** — Wait ten minutes after repeated failed logins. Login limits use a keyed account identifier and the immediate network peer, which can be shared behind a proxy.

## Render and Supabase

Deploy only after the project owner approves the database target, migration plan and release. Follow the [deployment checklist](docs/DEPLOYMENT.md) for all environment variables, private disk configuration and recovery steps. The following commands belong in the corresponding Render fields for a Python web service with a persistent disk and pre-deploy support.

| Render field | Value |
|---|---|
| Root directory | Repository root containing `config/wsgi.py` |
| Build | `python -m pip install -r requirements.txt && python manage.py collectstatic --noinput && python manage.py check --deploy` |
| Pre-deploy | `python manage.py migrate --noinput` |
| Start | `gunicorn config.wsgi:application --bind 0.0.0.0:$PORT --workers 2 --timeout 60` |

Never point automated tests at the live database. The test settings select an isolated in-memory database. Render uses PostgreSQL and fails closed on missing settings. Production profile photos require persistent private storage. No automatic deploy or remote migration is part of local setup.

## Project references

- [PD3 report](PD3-report.md)
- [File list and validation record](docs/CHANGES.md)
- [Database schema](docs/SCHEMA.md) and [Mermaid ERD](docs/ERD.md)
- [Roles and permissions](docs/PERMISSIONS.md)
- [User and code demonstration](docs/DEMO.md)
- [Deployment checklist](docs/DEPLOYMENT.md)

## Campus Building Locator

After applying `campus_safety.0004_building_directory` and `incident_reports.0004_incident_location`, sign in and open **Building locator** or use the search on a dashboard. Expand a building and floor to see the confirmed rooms. Students and teachers can start a report from a room or use **Campus Building Locator** in an open report to fill the location without losing their description.

The directory uses the supplied room ranges. Junior Library is listed under Allied with no confirmed floor. Standalone facilities have optional floor and room fields. Empty floor lists allow manual room entry. Nothing in the directory establishes a building's physical position or marks it safe.

Administrators can add, edit, archive and restore locations at `/locator/`. Enter one floor per line, such as `2: 201-207`. Use `3:` when room numbers are unknown. Separate named rooms with commas. Archive a location and create a new entry when replacing it. Renaming changes the building label displayed on existing reports because they reference the same building.
