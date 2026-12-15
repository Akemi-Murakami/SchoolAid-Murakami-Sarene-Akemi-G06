# SchoolAid | Project Development 3

**Developer:** Sarene Akemi Murakami
**Section:** CSIT327-G6
**Platform:** Django 6.1.3, HTML templates, CSS and JavaScript. Local SQLite and production Supabase PostgreSQL on Render.

## Goal and outcome

The central demonstration follows a report from a student through a school-approved response and back to the student. The student records the emergency type, building, floor, room and description. SchoolAid validates the form and returns a reference based on its database ID. An authorized responder reviews that same report, moves it to Responding and then Resolved, and the student sees the recorded changes in My reports.

## Delivered functionality

- Registration, email login, POST logout, password changes and private profiles remain in the accounts application. The dashboard and navigation reflect the signed-in role.
- Student counts are personal. Administrator totals, type chart and report filters use the database. The dashboard supports account verification, emergency contacts, announcements and building safety management.
- Both approved teams receive standard reports and urgent SOS alerts. Nurses can read medical narratives and security personnel can read non-medical narratives. Teacher assignments and guardian links limit which personal reports each account may read. Security officers need a separate grant for building safety.
- RTL and GLE building cards display the stored status, icon and update time. The initial status is Unverified. The six directory categories display school-entered details or an unavailable message.
- In-app notifications cover reports, transitions, approvals and announcements. Visible signed-in pages check for updates every eight seconds. A responder inbox receipt is recorded independently of read status and human acknowledgment. Mark-as-read actions use protected POST requests.
- The interface retains the navy, white and red SchoolAid palette, adds local icons, a compact mobile menu, keyboard focus styles, text status labels, required indicators and custom error screens.

## Integrity and privacy

The report, building and user relationships are preserved. A unique reporter and submission UUID pair prevents duplicate retries. Database checks constrain report types and statuses. Each conditional status write, history record and related notification is atomic. Unrecorded past changes remain undated.

Django hashes passwords, validates CSRF tokens and authenticates protected routes. Application queries enforce object scope. Login counters are shared through the database. Sessions expire after 30 minutes of inactivity. Uploaded photos are validated, resized and re-encoded. Private photo access uses the current session. Production uses secure cookies, HTTPS, restricted hosts and redacted Django logs. Search forms send typed queries in the POST body.

## Validation and release scope

All 77 Django tests passed on an isolated database. Django reported no system-check errors or missing migrations. Static collection completed. The offline deployment check retained two HSTS policy warnings, W005 and W021. See the [change list and validation record](docs/CHANGES.md). The presentation workflow was also exercised in headless Chrome with separate sessions for all six roles, then reviewed at desktop and mobile widths. The schema inventory was compared with tables and columns after a clean migration.

Render and Supabase deployment remain pending school approval. A live PostgreSQL connection, persistent disk, TLS proxy and actual school directory data require verification in the target environment. The system does not provide automatic dispatch, SMS, outbound email or live push delivery.

## Supporting material

- [Windows startup and Render commands](README.md)
- [Database schema](docs/SCHEMA.md) and [ERD](docs/ERD.md)
- [Role and permission matrix](docs/PERMISSIONS.md)
- [User and code demonstrations](docs/DEMO.md)
- [Deployment checklist](docs/DEPLOYMENT.md)
