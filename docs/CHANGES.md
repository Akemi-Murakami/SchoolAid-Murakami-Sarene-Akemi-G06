# SchoolAid file list and validation record

The list covers project source and documentation in the working tree. Some templates and migrations were already present as untracked files. Include them in the reviewed release. The generated local `.env`, virtual environment, local databases, uploads, test screenshots and collected static assets remain outside version control.

## Student–Guardian linking

- Added guardian self-service requests, administrator school-record approval/rejection/revocation, student flagging, and an auditable actor/time/action history with review notes.
- Switched report access, SOS/status notification delivery, notification inbox visibility, unread counts, and live-update scopes to verified relationship records. Legacy direct-link rows remain stored but are not authorization.
- Added guardian and student relationship dashboard/profile sections, privacy-limited emergency summaries, student-aware notification text, and an administrator relationship search/review page.
- Added `accounts.0006_guardianlinkevent_notes`; apply migrations only to the intended local or staging database after reviewing the deployment plan. No production database was modified.
- Added `accounts/services.py`, `accounts/test_guardian_links.py`, and the account templates for guardian requests and administrator review.

## Local verification

| Check | Result |
|---|---|
| Django check | Passed with `config.test_settings` |
| Migration drift | No model changes awaiting migrations |
| Django tests | 86 passed, including eight distribution tests, three timestamp tests, and nine guardian-link tests |
| Chrome walkthrough | The earlier shared-response walkthrough passed; it was not rerun for this feature |
| Database inventory | 21 model/support tables and 28 foreign key relationships checked in the isolated migrated test database |
| Static collection, dependency, offline deployment checks | Passed in the earlier shared-response validation; not rerun for this feature |

During development, an admin form import and a responder lookup using an unavailable custom manager method were corrected. The deployment check initially rejected the console email backend. Production now selects SMTP, and SchoolAid delivers notifications in-app. Live Supabase, the Render proxy, Gunicorn and persistent disk behavior still require authorized staging verification.

## Philippine report times

SchoolAid records submissions and status changes on the server. Report lists, dashboards, notifications and progress timelines show Philippine time (Asia/Manila, UTC+8). The optional date filter matches the original submission day in Manila, including dates that differ from UTC. Reports appear newest first. Authorized responders and administrators can also choose **Show SOS first**.

The existing `Report.created_at`, `ReportStatusHistory.updated_at` and `Notification.created_at` fields remain in use. No migration or data rewrite is needed. Tests cover midnight, retries, unchanged submission times, optional filtering, status updates and ordering. Chrome displayed the same Philippine timestamps with the browser set to Los Angeles at widths of 1366, 768 and 375 pixels.

- Views and filtering use `accounts/views.py`, `incident_reports/forms.py` and `incident_reports/views.py`.
- Report pages use `templates/incident_reports/detail.html` and `templates/incident_reports/list.html`.
- Shared templates under `templates/partials/` include `_timestamp.html`, `_report_row.html`, `_recent.html` and `_notice.html`.
- Tests are in `incident_reports/test_timestamps.py` and `incident_reports/test_distribution.py`. Validation notes are in `docs/CHANGES.md` and `PD3-report.md`.

## Shared response and SOS update

The existing submission UUID, responder permission, account links and status history remain in use. Both responder teams now receive each incident. Updated earlier tests that expected separate queues. New cases verify that restricted narratives and student names stay private, including during searches.

| Area | Files in this update |
|---|---|
| Access, dashboards and sessions | `accounts/context_processors.py`, `accounts/security.py`, `accounts/views.py`, `config/settings.py` |
| Reports | `incident_reports/forms.py`, `models.py`, `services.py`, `urls.py`, `views.py` and `migrations/0005_shared_sos_delivery.py` in the same app |
| Checks | `campus_safety/test_locator.py`, `incident_reports/tests.py`, `incident_reports/test_workflow.py`, `incident_reports/test_distribution.py` |
| Shared interface | `static/css/schoolaid.css`, `static/js/schoolaid.js`, `templates/base.html`, `templates/app_base.html` |
| Dashboards under `templates/dashboards/` | `student.html`, `admin.html`, `role_home.html` |
| Reports under `templates/incident_reports/` | `create.html`, `detail.html`, `list.html`, `notifications.html` |
| Shared templates under `templates/partials/` | `_notice.html`, `_recent.html`, `_report_row.html`, `_response_board.html` |
| Documentation | `README.md`, `PD3-report.md`, `docs/CHANGES.md`, `docs/DEMO.md`, `docs/ERD.md`, `docs/PERMISSIONS.md`, `docs/SCHEMA.md` |

## Earlier project changes

- [`.env.example`](../.env.example)
- [`.gitignore`](../.gitignore)
- [`PD3-report.md`](../PD3-report.md)
- [`accounts/admin.py`](../accounts/admin.py)
- [`accounts/context_processors.py`](../accounts/context_processors.py)
- [`accounts/forms.py`](../accounts/forms.py)
- [`accounts/models.py`](../accounts/models.py)
- [`accounts/views.py`](../accounts/views.py)
- [`campus_safety/models.py`](../campus_safety/models.py)
- [`config/settings.py`](../config/settings.py)
- [`config/test_settings.py`](../config/test_settings.py)
- [`incident_reports/forms.py`](../incident_reports/forms.py)
- [`incident_reports/models.py`](../incident_reports/models.py)
- [`incident_reports/urls.py`](../incident_reports/urls.py)
- [`incident_reports/views.py`](../incident_reports/views.py)
- [`requirements.txt`](../requirements.txt)
- [`static/css/schoolaid.css`](../static/css/schoolaid.css)
- [`templates/500.html`](../templates/500.html)
- [`templates/app_base.html`](../templates/app_base.html)
- [`templates/base.html`](../templates/base.html)
- [`templates/campus_safety/status.html`](../templates/campus_safety/status.html)
- [`templates/dashboards/admin.html`](../templates/dashboards/admin.html)
- [`templates/dashboards/role_home.html`](../templates/dashboards/role_home.html)
- [`templates/dashboards/student.html`](../templates/dashboards/student.html)
- [`templates/incident_reports/access.html`](../templates/incident_reports/access.html)
- [`templates/incident_reports/announcements.html`](../templates/incident_reports/announcements.html)
- [`templates/incident_reports/contacts.html`](../templates/incident_reports/contacts.html)
- [`templates/incident_reports/create.html`](../templates/incident_reports/create.html)
- [`templates/incident_reports/detail.html`](../templates/incident_reports/detail.html)
- [`templates/incident_reports/list.html`](../templates/incident_reports/list.html)
- [`templates/incident_reports/manage.html`](../templates/incident_reports/manage.html)
- [`templates/partials/_field.html`](../templates/partials/_field.html)

## New in this update

- [`README.md`](../README.md)
- [`accounts/migrations/0006_guardianlinkevent_notes.py`](../accounts/migrations/0006_guardianlinkevent_notes.py)
- [`accounts/services.py`](../accounts/services.py)
- [`accounts/test_guardian_links.py`](../accounts/test_guardian_links.py)
- [`accounts/migrations/0004_login_window.py`](../accounts/migrations/0004_login_window.py)
- [`accounts/security.py`](../accounts/security.py)
- [`accounts/test_security.py`](../accounts/test_security.py)
- [`docs/CHANGES.md`](../docs/CHANGES.md)
- [`docs/DEMO.md`](../docs/DEMO.md)
- [`docs/DEPLOYMENT.md`](../docs/DEPLOYMENT.md)
- [`docs/ERD.md`](../docs/ERD.md)
- [`docs/PERMISSIONS.md`](../docs/PERMISSIONS.md)
- [`docs/SCHEMA.md`](../docs/SCHEMA.md)
- [`incident_reports/apps.py`](../incident_reports/apps.py)
- [`incident_reports/migrations/0003_history_notifications_constraints.py`](../incident_reports/migrations/0003_history_notifications_constraints.py)
- [`incident_reports/services.py`](../incident_reports/services.py)
- [`incident_reports/signals.py`](../incident_reports/signals.py)
- [`incident_reports/test_workflow.py`](../incident_reports/test_workflow.py)
- [`setup_local.py`](../setup_local.py)
- [`static/js/schoolaid.js`](../static/js/schoolaid.js)
- [`templates/403.html`](../templates/403.html)
- [`templates/429.html`](../templates/429.html)
- [`templates/incident_reports/notifications.html`](../templates/incident_reports/notifications.html)
- [`templates/accounts/link_student.html`](../templates/accounts/link_student.html)
- [`templates/accounts/relationship_management.html`](../templates/accounts/relationship_management.html)
- [`templates/partials/_icon.html`](../templates/partials/_icon.html)
- [`templates/partials/_icons.html`](../templates/partials/_icons.html)
- [`templates/partials/_pagination.html`](../templates/partials/_pagination.html)
- [`templates/partials/_recent.html`](../templates/partials/_recent.html)
- [`templates/partials/_safety_badge.html`](../templates/partials/_safety_badge.html)
- [`templates/partials/_stats.html`](../templates/partials/_stats.html)

## Existing work retained in the working tree

- [`accounts/migrations/0003_user_linked_students_user_monitored_reporters.py`](../accounts/migrations/0003_user_linked_students_user_monitored_reporters.py)
- [`incident_reports/migrations/0002_announcement_emergencycontact_and_more.py`](../incident_reports/migrations/0002_announcement_emergencycontact_and_more.py)
- [`incident_reports/tests.py`](../incident_reports/tests.py)
