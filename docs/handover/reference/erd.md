# Entity-relationship diagram

Generated from the database by `tools/handover/generate.py`. Only keys are shown; see `data_dictionary.md` for every column.

```mermaid
erDiagram
    admin_areas {
        UUID id PK
        UUID parent_id FK
    }
    api_tokens {
        UUID id PK
        UUID user_id FK
    }
    app_config {
        VARCHAR key PK
    }
    assignments {
        UUID id PK
        UUID visit_point_id FK
        UUID collector_id FK
        UUID assigned_by FK
    }
    audit_logs {
        UUID id PK
    }
    backchecks {
        UUID id PK
        UUID visit_point_id FK
        UUID original_submission_id FK
        UUID original_collector_id FK
        UUID assigned_to FK
        UUID requested_by FK
        UUID flag_id FK
        UUID assignment_id FK
        UUID backcheck_submission_id FK
    }
    campaigns {
        UUID id PK
        UUID organisation_id FK
    }
    collector_day_summaries {
        UUID user_id PK,FK
        DATE local_date PK
    }
    consents {
        UUID id PK
        UUID user_id FK
    }
    device_events {
        UUID id PK
        UUID user_id FK
    }
    devices {
        UUID id PK
        UUID user_id FK
    }
    flag_actions {
        UUID id PK
        UUID flag_id FK
        UUID actor_id FK
    }
    flags {
        UUID id PK
        UUID campaign_id FK
        UUID collector_id FK
        UUID resolved_by FK
    }
    form_versions {
        UUID id PK
        UUID form_id FK
        UUID published_by FK
    }
    forms {
        UUID id PK
        UUID campaign_id FK
    }
    gps_points {
        UUID id PK
        TIMESTAMP recorded_at PK
    }
    heartbeats {
        UUID user_id PK,FK
    }
    integration_states {
        VARCHAR name PK
        UUID campaign_id PK,FK
    }
    kpis {
        UUID id PK
        UUID campaign_id FK
        UUID form_id FK
        UUID created_by FK
    }
    messages {
        UUID id PK
        UUID sender_id FK
        UUID recipient_id FK
        UUID team_id FK
        UUID flag_id FK
    }
    notifications {
        UUID id PK
        UUID user_id FK
    }
    organisations {
        UUID id PK
    }
    refresh_tokens {
        UUID id PK
        UUID user_id FK
    }
    routes_planned {
        UUID id PK
        UUID user_id FK
    }
    shifts {
        UUID id PK
        UUID user_id FK
        UUID device_id FK
    }
    stops {
        UUID id PK
        UUID user_id FK
        UUID visit_point_id FK
    }
    submission_media {
        UUID id PK
        UUID submission_id FK
    }
    submissions {
        UUID id PK
        UUID form_version_id FK
        UUID user_id FK
        UUID device_id FK
        UUID assignment_id FK
        UUID visit_point_id FK
    }
    team_members {
        UUID id PK
        UUID team_id FK
        UUID user_id FK
    }
    teams {
        UUID id PK
        UUID campaign_id FK
        UUID admin_area_id FK
    }
    user_area_access {
        UUID user_id PK,FK
        UUID admin_area_id PK,FK
    }
    users {
        UUID id PK
        UUID organisation_id FK
    }
    visit_points {
        UUID id PK
        UUID campaign_id FK
        UUID admin_area_id FK
    }
    work_area_presence {
        UUID user_id PK,FK
    }
    work_areas {
        UUID id PK
        UUID campaign_id FK
        UUID collector_id FK
        UUID created_by FK
    }
    admin_areas |o--o{ admin_areas : "parent_id"
    users ||--o{ api_tokens : "user_id"
    users |o--o{ assignments : "assigned_by"
    users ||--o{ assignments : "collector_id"
    visit_points ||--o{ assignments : "visit_point_id"
    users ||--o{ backchecks : "assigned_to"
    assignments ||--o{ backchecks : "assignment_id"
    submissions |o--o{ backchecks : "backcheck_submission_id"
    flags |o--o{ backchecks : "flag_id"
    users ||--o{ backchecks : "original_collector_id"
    submissions |o--o{ backchecks : "original_submission_id"
    users ||--o{ backchecks : "requested_by"
    visit_points ||--o{ backchecks : "visit_point_id"
    organisations ||--o{ campaigns : "organisation_id"
    users ||--o{ collector_day_summaries : "user_id"
    users ||--o{ consents : "user_id"
    users ||--o{ device_events : "user_id"
    users |o--o{ devices : "user_id"
    users |o--o{ flag_actions : "actor_id"
    flags ||--o{ flag_actions : "flag_id"
    campaigns |o--o{ flags : "campaign_id"
    users ||--o{ flags : "collector_id"
    users |o--o{ flags : "resolved_by"
    forms ||--o{ form_versions : "form_id"
    users |o--o{ form_versions : "published_by"
    campaigns ||--o{ forms : "campaign_id"
    users ||--o{ heartbeats : "user_id"
    campaigns ||--o{ integration_states : "campaign_id"
    campaigns ||--o{ kpis : "campaign_id"
    users |o--o{ kpis : "created_by"
    forms ||--o{ kpis : "form_id"
    flags |o--o{ messages : "flag_id"
    users |o--o{ messages : "recipient_id"
    users ||--o{ messages : "sender_id"
    teams |o--o{ messages : "team_id"
    users ||--o{ notifications : "user_id"
    users ||--o{ refresh_tokens : "user_id"
    users ||--o{ routes_planned : "user_id"
    devices |o--o{ shifts : "device_id"
    users ||--o{ shifts : "user_id"
    users ||--o{ stops : "user_id"
    visit_points |o--o{ stops : "visit_point_id"
    submissions ||--o{ submission_media : "submission_id"
    assignments |o--o{ submissions : "assignment_id"
    devices |o--o{ submissions : "device_id"
    form_versions ||--o{ submissions : "form_version_id"
    users ||--o{ submissions : "user_id"
    visit_points |o--o{ submissions : "visit_point_id"
    teams ||--o{ team_members : "team_id"
    users ||--o{ team_members : "user_id"
    admin_areas ||--o{ teams : "admin_area_id"
    campaigns ||--o{ teams : "campaign_id"
    admin_areas ||--o{ user_area_access : "admin_area_id"
    users ||--o{ user_area_access : "user_id"
    organisations ||--o{ users : "organisation_id"
    admin_areas |o--o{ visit_points : "admin_area_id"
    campaigns ||--o{ visit_points : "campaign_id"
    users ||--o{ work_area_presence : "user_id"
    campaigns ||--o{ work_areas : "campaign_id"
    users ||--o{ work_areas : "collector_id"
    users |o--o{ work_areas : "created_by"
```
