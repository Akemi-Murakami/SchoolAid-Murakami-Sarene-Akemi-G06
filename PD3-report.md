# SchoolAid Project Development 3

## Scope and outstanding PD2 issues

The checkout contains registration, login and logout, role-based dashboards, and user profiles. Emergency reporting, verification, and announcements appear as dashboard placeholders. The PD2 report and its issue list were unavailable in this checkout, so closure of the reported PD2 issues could not be verified.

## Sidebar scope

This section records the PD3 scope. Campus Safety Status was subsequently implemented as a separate increment in the `campus_safety` Django app.

The student dashboard links to the implemented profile workflow, and the sidebar marks the current page. The configured database and tracked application files contain no report model or responder queue, building safety records, or emergency contact directory. Those sidebar entries remain placeholders pending the PD2 source or a future increment.

- Emergency reporting and My Reports need persistent incidents, an authorized responder queue, and report history scoped to the person who submitted it.
- Campus Safety Status would display RTL Building and GLE Building as Unverified until an administrator or security employee verifies them. The proposed cards use two columns on desktop and one on mobile, with timestamps and a status legend.
- Emergency Contacts needs verified numbers from the school or relevant department before call buttons can be displayed.

## Hardening completed

- Registration and profile edits validate input on the server, normalize email addresses, and report duplicate emails. Successful writes redirect after POST. Database writes run inside transactions, and profile edits only write fields that changed.
- The application enforces dashboard roles in the views. Profile changes and photo downloads use the signed-in account, regardless of any supplied account ID. Profile photos require login and are served through the profile view’s photo endpoint.
- POST forms use CSRF tokens. Profile edits and password changes save through POST, and logout requires POST. The application uses Django’s ORM and template autoescaping.
- SchoolAid displays custom 404 and 500 pages with `DJANGO_DEBUG=False`. Invalid profile URLs and missing photos return 404.
- The role field has explicit choices, email and role names keep their uniqueness constraints, and referenced roles are protected from deletion. The administrator list fetches related roles with the user records. Account and role deletions are available through Django admin, which includes a confirmation screen.

## Verification and database setup

`python manage.py test` passed all 26 tests. The suite uses an isolated SQLite database and covers valid and invalid submissions, login requirements, cross-account access, role restrictions, CSRF, error pages, and student dashboard navigation. Django’s system check passed, `makemigrations` detected no changes, and `migrate` found no pending migrations.

For a local demonstration, run `python manage.py migrate` and then `python manage.py runserver --insecure`. The development server flag serves the CSS while debug pages are disabled. Open `http://127.0.0.1:8000/login/` and register a SchoolAid account if needed.

For Supabase, set `DB_BACKEND=postgresql` in the local `.env`, fill in the database name, host, username, port, and password from the project’s Session pooler configuration, and set `DB_SSLMODE=require`. Run `python manage.py showmigrations` to check the connection before applying migrations. Supabase verification is pending because the local configuration lacks the project’s connection details.
