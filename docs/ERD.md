# SchoolAid entity relationships

The diagram uses actual table and column names. Each row on the right references one parent on the left, or zero or one for nullable references. A parent may have zero or many matching child rows. `accounts_guardianlinkrequest` is the authoritative relationship record: only its `verified` state grants guardian access. The legacy directed `accounts_user_linked_students` table remains for existing data but does not grant access.

Student ID is the Student account's `user_id`. Guardian requests stay pending until an administrator confirms school records. `accounts_guardianlinkevent` records each request, review, flag, and revocation. A regular report requires a building or campus area. An SOS may omit it. Each recipient has a separate notification pointing to the same report or relationship event. The status history identifies the person and time for acknowledgment and resolution.

The independent login counter, directory and session tables have no foreign keys. Table constraints and deletion behavior appear in the [database schema](SCHEMA.md).

```mermaid
erDiagram
    accounts_loginwindow {
        CharField digest PK
        PositiveIntegerField attempts
        DateTimeField expires_at
    }
    accounts_role {
        AutoField role_id PK
        CharField role_name UK
    }
    accounts_user {
        CharField password
        DateTimeField last_login
        BooleanField is_superuser
        AutoField user_id PK
        IntegerField role_id FK
        CharField full_name
        EmailField email UK
        CharField contact_number
        ImageField profile_photo
        BooleanField is_active
        BooleanField is_staff
        DateTimeField created_at
    }
    accounts_guardianlinkrequest {
        BigAutoField id PK
        IntegerField guardian_id FK
        PositiveIntegerField student_number
        CharField student_name
        IntegerField student_id FK
        CharField relationship_type
        CharField status
        DateTimeField created_at
        DateTimeField verified_at
        IntegerField verified_by_id FK
        DateTimeField flagged_at
        PositiveIntegerField revision
    }
    accounts_guardianlinkevent {
        BigAutoField id PK
        BigIntegerField link_id FK
        IntegerField actor_id FK
        CharField action
        CharField relationship_type
        CharField notes
        DateTimeField created_at
    }
    accounts_user_groups {
        BigAutoField id PK
        IntegerField user_id FK
        IntegerField group_id FK
    }
    accounts_user_linked_students {
        BigAutoField id PK
        IntegerField from_user_id FK
        IntegerField to_user_id FK
    }
    accounts_user_monitored_reporters {
        BigAutoField id PK
        IntegerField from_user_id FK
        IntegerField to_user_id FK
    }
    accounts_user_user_permissions {
        BigAutoField id PK
        IntegerField user_id FK
        IntegerField permission_id FK
    }
    auth_group {
        AutoField id PK
        CharField name UK
    }
    auth_group_permissions {
        AutoField id PK
        IntegerField group_id FK
        IntegerField permission_id FK
    }
    auth_permission {
        AutoField id PK
        CharField name
        IntegerField content_type_id FK
        CharField codename
    }
    campus_safety_building {
        BigAutoField id PK
        CharField name UK
        BooleanField is_area
        BooleanField is_listed
        JSONField floors
        CharField status
        DateTimeField updated_at
    }
    django_admin_log {
        AutoField id PK
        DateTimeField action_time
        IntegerField user_id FK
        IntegerField content_type_id FK
        TextField object_id
        CharField object_repr
        PositiveSmallIntegerField action_flag
        TextField change_message
    }
    django_content_type {
        AutoField id PK
        CharField app_label
        CharField model
    }
    django_session {
        CharField session_key PK
        TextField session_data
        DateTimeField expire_date
    }
    incident_reports_announcement {
        BigAutoField id PK
        TextField message
        DateTimeField created_at
    }
    incident_reports_emergencycontact {
        BigAutoField id PK
        CharField department
        CharField name
        CharField phone
        CharField availability
    }
    incident_reports_notification {
        BigAutoField id PK
        IntegerField recipient_id FK
        CharField kind
        BigIntegerField report_id FK
        CharField status
        BigIntegerField announcement_id FK
        BigIntegerField link_event_id FK
        DateTimeField created_at
        DateTimeField read_at
    }
    incident_reports_report {
        BigAutoField id PK
        IntegerField reporter_id FK
        IntegerField affected_student_id FK
        BigIntegerField building_id FK
        CharField priority
        DateTimeField received_at
        CharField emergency_type
        CharField floor
        CharField room
        CharField location_details
        TextField description
        DateTimeField created_at
        CharField status
        UUIDField submission_id
    }
    incident_reports_reportstatushistory {
        BigAutoField id PK
        BigIntegerField report_id FK
        CharField previous_status
        CharField new_status
        IntegerField updated_by_id FK
        DateTimeField updated_at
    }
    accounts_role ||--o{ accounts_user : "role_id"
    accounts_user ||--o{ accounts_guardianlinkrequest : "guardian_id"
    accounts_user |o--o{ accounts_guardianlinkrequest : "student_id"
    accounts_user |o--o{ accounts_guardianlinkrequest : "verified_by_id"
    accounts_guardianlinkrequest ||--o{ accounts_guardianlinkevent : "link_id"
    accounts_user ||--o{ accounts_guardianlinkevent : "actor_id"
    accounts_user ||--o{ accounts_user_groups : "user_id"
    auth_group ||--o{ accounts_user_groups : "group_id"
    accounts_user ||--o{ accounts_user_linked_students : "from_user_id"
    accounts_user ||--o{ accounts_user_linked_students : "to_user_id"
    accounts_user ||--o{ accounts_user_monitored_reporters : "from_user_id"
    accounts_user ||--o{ accounts_user_monitored_reporters : "to_user_id"
    accounts_user ||--o{ accounts_user_user_permissions : "user_id"
    auth_permission ||--o{ accounts_user_user_permissions : "permission_id"
    auth_group ||--o{ auth_group_permissions : "group_id"
    auth_permission ||--o{ auth_group_permissions : "permission_id"
    django_content_type ||--o{ auth_permission : "content_type_id"
    accounts_user ||--o{ django_admin_log : "user_id"
    django_content_type |o--o{ django_admin_log : "content_type_id"
    accounts_user ||--o{ incident_reports_notification : "recipient_id"
    incident_reports_report |o--o{ incident_reports_notification : "report_id"
    incident_reports_announcement |o--o{ incident_reports_notification : "announcement_id"
    accounts_guardianlinkevent |o--o{ incident_reports_notification : "link_event_id"
    accounts_user ||--o{ incident_reports_report : "reporter_id"
    accounts_user |o--o{ incident_reports_report : "affected_student_id"
    campus_safety_building |o--o{ incident_reports_report : "building_id"
    incident_reports_report ||--o{ incident_reports_reportstatushistory : "report_id"
    accounts_user ||--o{ incident_reports_reportstatushistory : "updated_by_id"
```
