# SchoolAid database schema

This inventory uses Django field types. It was checked against tables and columns in a clean migrated test database. It includes Django support tables and auto-created many-to-many tables. The migration recorder `django_migrations` is maintained separately by Django.

A nullable column permits SQL NULL. Optional text fields can also use the empty string. Delete rules refer to Django ORM operations. File fields contain paths relative to private storage. See the [relationship diagram](ERD.md).

## Application rules

- Each user has one school role. A guardian's `GuardianLinkRequest` becomes authoritative only after an administrator records approval against school records. A unique guardian/student-ID constraint prevents duplicate pairs. The older `User_linked_students` records are retained but are not used to grant access. Teacher-to-reporter assignments remain a separate directed relationship. Permissions can come directly or through a group.
- Student ID is the Student account's `accounts_user.user_id`. A claimed ID or name does not authorize access. Pending claims reveal no matched student details to the guardian. Relationship decisions and student flags are retained in `GuardianLinkEvent`.
- The report reference is its primary key. Each reporter and submission UUID pair is unique. Types are medical, fire, natural_disaster, security and other. Status is pending, responding or resolved. The database constrains both sets.
- Migration `incident_reports.0005_shared_sos_delivery` keeps prior reports at `standard` priority and leaves historical inbox delivery times unknown. The `report_priority_location` check accepts `sos` or `standard` with a building. The regular form requires a description and validates the location. SOS may omit either. An unspecified SOS type uses the existing Other category.
- `received_at` records the first new-report notification written to an approved responder inbox in the submission transaction. An administrator or guardian notification alone does not set this timestamp. Each notification's `read_at` is independent. The Responding history event records human acknowledgment.
- History permits only pending to responding and responding to resolved. A report can enter each recorded stage once. Creation time supplies the submission milestone. No historical transition times are backfilled.
- Notifications store references and optional status snapshots. Access notices need neither a report nor an announcement. Recipient and read time have a composite index. Reading a notification rechecks its current scope.
- Guardian emergency notifications reference the report and are visible only while the recipient has a verified relationship with that report's student. Guardian summaries omit private medical narratives and exact room/direction details. Revoking a relationship immediately removes report and notification access.
- Building status is safe, caution, unsafe or unverified. The default is unverified. Contact categories are clinic, nurse, security, admin, local and fire.
- Login windows use keyed digests and an indexed expiration time. Each directed link or membership pair is unique.

## accounts.LoginWindow (`accounts_loginwindow`)

| Column | Django field | Nullable | Key or reference |
|---|---|---|---|
| `digest` | CharField(64) | No | PK |
| `attempts` | PositiveIntegerField | No |  |
| `expires_at` | DateTimeField | No |  |

## accounts.Role (`accounts_role`)

| Column | Django field | Nullable | Key or reference |
|---|---|---|---|
| `role_id` | AutoField | No | PK |
| `role_name` | CharField(50) | No | UK |

## accounts.User (`accounts_user`)

| Column | Django field | Nullable | Key or reference |
|---|---|---|---|
| `password` | CharField(128) | No |  |
| `last_login` | DateTimeField | Yes |  |
| `is_superuser` | BooleanField | No |  |
| `user_id` | AutoField | No | PK |
| `role_id` | ForeignKey | No | FK `accounts_role.role_id` (PROTECT) |
| `full_name` | CharField(150) | No |  |
| `email` | EmailField(150) | No | UK |
| `contact_number` | CharField(20) | No |  |
| `profile_photo` | ImageField(100) | Yes |  |
| `is_active` | BooleanField | No |  |
| `is_staff` | BooleanField | No |  |
| `created_at` | DateTimeField | No |  |

## accounts.GuardianLinkRequest (`accounts_guardianlinkrequest`)

| Column | Django field | Nullable | Key or reference |
|---|---|---|---|
| `id` | BigAutoField | No | PK |
| `guardian_id` | ForeignKey | No | FK `accounts_user.user_id` (PROTECT) |
| `student_number` | PositiveIntegerField | No | Claimed Student account `user_id` |
| `student_name` | CharField(150) | No | Name supplied for school-record review |
| `student_id` | ForeignKey | Yes | FK `accounts_user.user_id` (PROTECT); candidate, not an access grant |
| `relationship_type` | CharField(10) | No | mother, father or guardian |
| `status` | CharField(10) | No | pending, verified, rejected or revoked |
| `created_at` | DateTimeField | Yes | Request timestamp |
| `verified_at` | DateTimeField | Yes | Approval timestamp |
| `verified_by_id` | ForeignKey | Yes | FK `accounts_user.user_id` (PROTECT) |
| `flagged_at` | DateTimeField | Yes | Student flag timestamp |
| `revision` | PositiveIntegerField | No | Resubmission counter |

Unique together: `guardian_id`, `student_number`. Check constraints require a matched student account for verified and revoked states and require any linked candidate ID to match the claimed Student ID.

## accounts.GuardianLinkEvent (`accounts_guardianlinkevent`)

| Column | Django field | Nullable | Key or reference |
|---|---|---|---|
| `id` | BigAutoField | No | PK |
| `link_id` | ForeignKey | No | FK `accounts_guardianlinkrequest.id` (PROTECT) |
| `actor_id` | ForeignKey | No | FK `accounts_user.user_id` (PROTECT) |
| `action` | CharField(10) | No | request, approve, reject, revoke, flag or review |
| `relationship_type` | CharField(10) | No | Type at time of action |
| `notes` | CharField(500) | No | Administrative or flag notes |
| `created_at` | DateTimeField | No | Action timestamp |

## accounts.User_groups (`accounts_user_groups`)

| Column | Django field | Nullable | Key or reference |
|---|---|---|---|
| `id` | BigAutoField | No | PK |
| `user_id` | ForeignKey | No | FK `accounts_user.user_id` (CASCADE) |
| `group_id` | ForeignKey | No | FK `auth_group.id` (CASCADE) |

Unique together: `user_id`, `group_id`.

## accounts.User_linked_students (`accounts_user_linked_students`)

| Column | Django field | Nullable | Key or reference |
|---|---|---|---|
| `id` | BigAutoField | No | PK |
| `from_user_id` | ForeignKey | No | FK `accounts_user.user_id` (CASCADE) |
| `to_user_id` | ForeignKey | No | FK `accounts_user.user_id` (CASCADE) |

Unique together: `from_user_id`, `to_user_id`.

## accounts.User_monitored_reporters (`accounts_user_monitored_reporters`)

| Column | Django field | Nullable | Key or reference |
|---|---|---|---|
| `id` | BigAutoField | No | PK |
| `from_user_id` | ForeignKey | No | FK `accounts_user.user_id` (CASCADE) |
| `to_user_id` | ForeignKey | No | FK `accounts_user.user_id` (CASCADE) |

Unique together: `from_user_id`, `to_user_id`.

## accounts.User_user_permissions (`accounts_user_user_permissions`)

| Column | Django field | Nullable | Key or reference |
|---|---|---|---|
| `id` | BigAutoField | No | PK |
| `user_id` | ForeignKey | No | FK `accounts_user.user_id` (CASCADE) |
| `permission_id` | ForeignKey | No | FK `auth_permission.id` (CASCADE) |

Unique together: `user_id`, `permission_id`.

## auth.Group (`auth_group`)

| Column | Django field | Nullable | Key or reference |
|---|---|---|---|
| `id` | AutoField | No | PK |
| `name` | CharField(150) | No | UK |

## auth.Group_permissions (`auth_group_permissions`)

| Column | Django field | Nullable | Key or reference |
|---|---|---|---|
| `id` | AutoField | No | PK |
| `group_id` | ForeignKey | No | FK `auth_group.id` (CASCADE) |
| `permission_id` | ForeignKey | No | FK `auth_permission.id` (CASCADE) |

Unique together: `group_id`, `permission_id`.

## auth.Permission (`auth_permission`)

| Column | Django field | Nullable | Key or reference |
|---|---|---|---|
| `id` | AutoField | No | PK |
| `name` | CharField(255) | No |  |
| `content_type_id` | ForeignKey | No | FK `django_content_type.id` (CASCADE) |
| `codename` | CharField(100) | No |  |

Unique together: `content_type_id`, `codename`.

## campus_safety.Building (`campus_safety_building`)

| Column | Django field | Nullable | Key or reference |
|---|---|---|---|
| `id` | BigAutoField | No | PK |
| `name` | CharField(100) | No | UK |
| `is_area` | BooleanField | No | Standalone location with optional floor and room |
| `is_listed` | BooleanField | No | Archived entries remain available to existing reports |
| `floors` | JSONField | No | Floor labels mapped to confirmed room lists. An empty list allows manual entry. An empty key holds named rooms without a confirmed floor |
| `status` | CharField(10) | No |  |
| `updated_at` | DateTimeField | Yes |  |

## admin.LogEntry (`django_admin_log`)

| Column | Django field | Nullable | Key or reference |
|---|---|---|---|
| `id` | AutoField | No | PK |
| `action_time` | DateTimeField | No |  |
| `user_id` | ForeignKey | No | FK `accounts_user.user_id` (CASCADE) |
| `content_type_id` | ForeignKey | Yes | FK `django_content_type.id` (SET_NULL) |
| `object_id` | TextField | Yes |  |
| `object_repr` | CharField(200) | No |  |
| `action_flag` | PositiveSmallIntegerField | No |  |
| `change_message` | TextField | No |  |

## contenttypes.ContentType (`django_content_type`)

| Column | Django field | Nullable | Key or reference |
|---|---|---|---|
| `id` | AutoField | No | PK |
| `app_label` | CharField(100) | No |  |
| `model` | CharField(100) | No |  |

Unique together: `app_label`, `model`.

## sessions.Session (`django_session`)

| Column | Django field | Nullable | Key or reference |
|---|---|---|---|
| `session_key` | CharField(40) | No | PK |
| `session_data` | TextField | No |  |
| `expire_date` | DateTimeField | No |  |

## incident_reports.Announcement (`incident_reports_announcement`)

| Column | Django field | Nullable | Key or reference |
|---|---|---|---|
| `id` | BigAutoField | No | PK |
| `message` | TextField(2000) | No |  |
| `created_at` | DateTimeField | No |  |

## incident_reports.EmergencyContact (`incident_reports_emergencycontact`)

| Column | Django field | Nullable | Key or reference |
|---|---|---|---|
| `id` | BigAutoField | No | PK |
| `department` | CharField(12) | No |  |
| `name` | CharField(150) | No |  |
| `phone` | CharField(30) | No |  |
| `availability` | CharField(150) | No |  |

## incident_reports.Notification (`incident_reports_notification`)

| Column | Django field | Nullable | Key or reference |
|---|---|---|---|
| `id` | BigAutoField | No | PK |
| `recipient_id` | ForeignKey | No | FK `accounts_user.user_id` (CASCADE) |
| `kind` | CharField(10) | No |  |
| `report_id` | ForeignKey | Yes | FK `incident_reports_report.id` (CASCADE) |
| `status` | CharField(10) | No |  |
| `announcement_id` | ForeignKey | Yes | FK `incident_reports_announcement.id` (CASCADE) |
| `link_event_id` | ForeignKey | Yes | FK `accounts_guardianlinkevent.id` (CASCADE) |
| `created_at` | DateTimeField | No |  |
| `read_at` | DateTimeField | Yes |  |

## incident_reports.Report (`incident_reports_report`)

| Column | Django field | Nullable | Key or reference |
|---|---|---|---|
| `id` | BigAutoField | No | PK |
| `reporter_id` | ForeignKey | No | FK `accounts_user.user_id` (PROTECT) |
| `affected_student_id` | ForeignKey | Yes | FK `accounts_user.user_id` (PROTECT) |
| `building_id` | ForeignKey | Yes | FK `campus_safety_building.id` (PROTECT), optional for SOS |
| `priority` | CharField(8) | No | `standard` or `sos` |
| `received_at` | DateTimeField | Yes | First verified responder inbox delivery |
| `emergency_type` | CharField(20) | No |  |
| `floor` | CharField(30) | No |  |
| `room` | CharField(30) | No |  |
| `location_details` | CharField(250) | No | Optional directions |
| `description` | TextField(2000) | No | May be empty for SOS |
| `created_at` | DateTimeField | No |  |
| `status` | CharField(10) | No |  |
| `submission_id` | UUIDField | No |  |

Unique together: `reporter_id`, `submission_id`.

## incident_reports.ReportStatusHistory (`incident_reports_reportstatushistory`)

| Column | Django field | Nullable | Key or reference |
|---|---|---|---|
| `id` | BigAutoField | No | PK |
| `report_id` | ForeignKey | No | FK `incident_reports_report.id` (CASCADE) |
| `previous_status` | CharField(10) | No |  |
| `new_status` | CharField(10) | No |  |
| `updated_by_id` | ForeignKey | No | FK `accounts_user.user_id` (PROTECT) |
| `updated_at` | DateTimeField | No |  |

Unique together: `report_id`, `new_status`.
