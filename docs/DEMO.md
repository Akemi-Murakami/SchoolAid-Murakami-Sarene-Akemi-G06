# Final presentation guide

## Rehearse in a disposable local database

Use this only on the development workstation with the generated local `.env`. Stop any other local server first. The demo uses separate SQLite and upload paths. Keep the terminal open so the environment flags apply to every command.

```powershell
$python = ".\venv\Scripts\python.exe"
$env:DJANGO_ENV = "development"
$env:DB_BACKEND = "sqlite"
$env:SCHOOLAID_DEMO = "1"
& $python manage.py shell -c "from django.conf import settings as s; assert s.DEMO and str(s.DATABASES['default']['NAME']).endswith('demo.sqlite3')"
if ($LASTEXITCODE -ne 0) { throw "Stop and verify the demo settings." }
& $python manage.py migrate
& $python manage.py createsuperuser
& $python manage.py runserver 127.0.0.1:8000
```

Skip `createsuperuser` when a demo administrator already exists. Use [local sign-in](http://127.0.0.1:8000/login/). Use only school-approved training identities and a clearly labeled exercise. Never use real student medical information in a presentation. Do not call directory numbers during a rehearsal. Close the terminal after stopping the server to clear the demo flags.

## User demonstration

1. Use separate browser sessions for the test student, teacher, guardian, nurse, security officer and administrator. Show the restricted dashboard before approving a responder.
2. In **Verification**, approve both responders. As the guardian, submit a student-link request; as the administrator, verify it in **Student–Guardian relationships** using the disposable school records. Leave the teacher unassigned at first. Open the response dashboards and guardian inbox.
3. Submit a regular medical exercise as the student. Check the reference, submission time and inbox delivery. Allow about eight seconds for visible tabs to update. Both responders see the same location. Only the nurse sees the medical narrative among those two roles. The unassigned teacher cannot open the case.
4. Mark a notice read. Check the report is still Pending. Select **Respond** as nurse, then **Resolve** as security. Verify the sender and guardian see the changes, with separate actor names and timestamps. Check the administrator's queue and filter by priority.
5. Open **SOS Emergency** as the teacher. Use only the disposable demo database. Confirm **Send SOS alert** to record it immediately, then add an optional exercise location on the report page. Check the urgent section on both dashboards. A teacher's report without an affected student stays out of the guardian inbox.
6. Assign the teacher to the student and repeat with that student selected. The verified guardian now receives a privacy-limited alert. Revoke the relationship or flag it as the student, then verify that prior report URLs and emergency notices become inaccessible.
7. Test building safety updates separately using the appropriate safety grant. Publish an exercise announcement without personal information and verify the guardian inbox.

## Code demonstration

| Step | Where to look | What to explain |
|---|---|---|
| Sign in and authorize | `accounts/decorators.py`, `accounts/security.py`, `accounts/context_processors.py` | Login, rate limits and sidebar counts |
| Submit | `incident_reports/forms.py` and `views.report_create` | Required fields, active assigned students and the UUID hidden field |
| Persist once | `incident_reports/services.py`, `submit_report` | Reporter plus submission token is unique. Retries return the existing report |
| Route | `responder_reports`, `notify_report` and `visible_notifications` | One report, scoped queues and recipient-specific notices with current-access checks |
| Respond | `ReportStatusForm` and `update_status` | Validate next stage. A conditional update checks the previous state. A transaction joins the update, history and notifications |
| Track | `timeline` and `templates/incident_reports/detail.html` | Use report creation time and recorded history. Missing times stay unknown |
| Verify | `incident_reports/test_distribution.py`, `incident_reports/test_workflow.py`, `accounts/test_security.py` | Demonstrate rollback, stale writes, access revocation, privacy and production guards |

In a separate PowerShell window at the project root, run the automated presentation test on an isolated database.

```powershell
.\venv\Scripts\python.exe manage.py test incident_reports.test_distribution --settings=config.test_settings -v 2
```

The tests cover both submission types, both senders, cross-team handoff, retries, revocation, confidential fields, automatic update access, CSRF and transaction rollback.
