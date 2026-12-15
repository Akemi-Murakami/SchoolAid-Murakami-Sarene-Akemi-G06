# Role and permission matrix

All six roles can sign in, manage their own profile, change their own password, read campus safety and verified contacts, and read or mark their own currently authorized notifications. Both approved response teams can see the sender name and role, type, priority, location, status and event times. The primary team can also read and search the description and see the affected student. Keep private details out of location directions.

| Role | Submit | Report read scope | Change report status | Building safety | Other access |
|---|---|---|---|---|---|
| Student | Yes | Own submissions only | No | Read | Personal counts and recent reports |
| Teacher | Yes | Own reports, assigned reporters and cases involving assigned students | No | Read | May select an assigned active student when reporting |
| Administrator | No | All reports and history | Yes | Read and update | Manage verified links, grants, contacts and announcements. View all counts |
| School Nurse | No | All regular and SOS reports after approval | Yes, after approval | Read | Medical narratives and affected student details |
| Security Personnel | No | All regular and SOS reports after approval | Yes, after approval | Update with separate grant | Non-medical narratives and affected student details |
| Parent/Guardian | No | Verified linked students' emergency summaries; no report narratives or exact room/direction details | No | Read | Link students for school review; receive verified-child emergency/status notices and school-wide announcements |

## School verification

1. Registration excludes Administrator. A self-selected role never assigns Django staff privileges, school links or responder permissions. The school checks the identity of the person controlling the account through its own records. An editable name or email is insufficient evidence.
2. Guardians use **Link a student** to submit a Student ID, full name, and relationship type. A submitted claim remains pending and grants no student or report access. Open **Student–Guardian relationships** as an administrator, search the claim, verify it against approved school records, then approve or reject it. Revocation and student flags are recorded with actor, time, and notes. Teacher assignments remain in **Verification**.
3. For a nurse or security officer, grant `incident_reports.respond_to_report` only after verification. Separately grant `campus_safety.update_safety_status` for authorized security officers. These are independent permissions. Administrators can manage reports and safety by role.
4. Direct grants are managed in SchoolAid. Existing Django group and superuser permissions remain effective. To fully revoke access also review those permissions in Django admin. Keep Django `is_staff`, superuser status and account-edit permissions restricted to trusted school operators. Review and remove obsolete permissions and assignments whenever roles change.
5. Approval notifications are sent for direct and group responder grants. An inbox rechecks current permissions and relationships on each request, including unread counts. Revocation hides old restricted notices. School-wide guardian announcements must contain no private case information.

## Enforcement

- Student and teacher submissions automatically notify all active approved responders and administrators. Verified guardians receive notices for a student sender or an assigned affected student named by a teacher. Guardian notifications include the linked student, reference, type, time, and status; SOS location is limited to the campus building while active. Medical narratives and exact room/direction details remain restricted. Only explicitly assigned teachers can monitor others. Status events also notify the sender and currently verified guardians. Access is evaluated again when sending and viewing.
- My reports and its detail view use the signed-in student or teacher as reporter. Received Reports, history, filtering, notifications and status changes use authorized scopes. Hidden navigation is never the access check.
- Only pending to responding and responding to resolved are accepted. The update, history event and notifications share a database transaction. Existing report records remain in place.
- URL access outside an account's scope returns a login redirect, a dashboard redirect, 403 or 404, depending on the route. Changes use CSRF-protected POST.
