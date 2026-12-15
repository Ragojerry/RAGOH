# API reference (generated)

Generated from the running FastAPI application by `tools/handover/generate.py`. For every operation: authentication, roles, parameters, request fields (type, required, validation) and response fields per status code. Schemas named here are defined in `openapi.yaml` (components/schemas). Errors use the body `{"detail": "message"}` (or a list of field errors for 422). See Document 06 for conventions, examples, database operations and related screens.

## admin areas

### GET `/api/v1/admin-areas`

**List Areas**

- Source: `backend/app/api/v1/areas.py:25` (`list_areas`)
- Authentication: Bearer access token (JWT) · Roles: any signed-in user
- Notes: geographic/team scope applied

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `level` | query | AreaLevel or null | no |  |  |
| `parent_id` | query | string (uuid) or null | no |  |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | array of AdminAreaOut |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |

### POST `/api/v1/admin-areas`

**Create Area**

- Source: `backend/app/api/v1/areas.py:40` (`create_area`)
- Authentication: Bearer access token (JWT) · Roles: admin

Request body (`application/json`, required): **AdminAreaCreate**

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `name` | string | yes | minLength=1, maxLength=200 |  |
| `code` | string | yes | minLength=1, maxLength=64 |  |
| `level` | AreaLevel | yes |  |  |
| `parent_id` | string (uuid) or null | no |  |  |
| `geometry` | object or null | no |  | GeoJSON Polygon or MultiPolygon (WGS84) |

| Status | Meaning | Body |
|---|---|---|
| 201 | Successful Response | AdminAreaOut |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### POST `/api/v1/admin-areas/import`

**Import Areas** — GeoJSON FeatureCollection; each feature's properties need `code`, `name`, `level` and optionally `parent_code`. Parents may appear anywhere in the file. With dry_run=true nothing is saved; you get the report only.

- Source: `backend/app/api/v1/areas.py:61` (`import_areas`)
- Authentication: Bearer access token (JWT) · Roles: admin

Request body (`multipart/form-data`, required): **Body_import_areas_api_v1_admin_areas_import_post**

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `file` | string | yes |  |  |
| `dry_run` | boolean | no | default=False |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | ImportReport |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

## audit

### GET `/api/v1/audit-logs`

**List Audit Logs**

- Source: `backend/app/api/v1/audit_logs.py:49` (`list_audit_logs`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `action` | query | string or null | no |  |  |
| `privacy_only` | query | boolean | no | default=False |  |
| `user_id` | query | string (uuid) or null | no |  | entries by or about this user |
| `date_from` | query | string (date) or null | no |  |  |
| `date_to` | query | string (date) or null | no |  |  |
| `limit` | query | integer | no | minimum=1, maximum=500, default=100 |  |
| `offset` | query | integer | no | minimum=0, default=0 |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | AuditPage |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

## auth

### POST `/api/v1/auth/login`

**Login**

- Source: `backend/app/api/v1/auth.py:50` (`login`)
- Authentication: none (public)
- Notes: can also return 403 from checks inside the function

Request body (`application/json`, required): **LoginIn**

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `username` | string | yes | minLength=1, maxLength=80 |  |
| `password` | string | yes | minLength=1, maxLength=200 |  |
| `device_id` | string (uuid) or null | no |  |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | app__schemas__TokenOut |
| 422 | Validation Error | HTTPValidationError |

### POST `/api/v1/auth/logout`

**Logout**

- Source: `backend/app/api/v1/auth.py:125` (`logout`)
- Authentication: none (public)

Request body (`application/json`, required): **RefreshIn**

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `refresh_token` | string | yes | minLength=20 |  |

| Status | Meaning | Body |
|---|---|---|
| 204 | Successful Response | — |
| 422 | Validation Error | HTTPValidationError |

### GET `/api/v1/auth/me`

**Me**

- Source: `backend/app/api/v1/auth.py:136` (`me`)
- Authentication: Bearer access token (JWT) · Roles: any signed-in user

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | UserOut |
| 401 | Not authenticated / invalid token | `{detail}` |

### POST `/api/v1/auth/refresh`

**Refresh**

- Source: `backend/app/api/v1/auth.py:93` (`refresh`)
- Authentication: none (public)

Request body (`application/json`, required): **RefreshIn**

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `refresh_token` | string | yes | minLength=20 |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | app__schemas__TokenOut |
| 422 | Validation Error | HTTPValidationError |

## campaigns

### GET `/api/v1/campaigns`

**List Campaigns**

- Source: `backend/app/api/v1/campaigns.py:16` (`list_campaigns`)
- Authentication: Bearer access token (JWT) · Roles: any signed-in user

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | array of CampaignOut |
| 401 | Not authenticated / invalid token | `{detail}` |

### POST `/api/v1/campaigns`

**Create Campaign**

- Source: `backend/app/api/v1/campaigns.py:27` (`create_campaign`)
- Authentication: Bearer access token (JWT) · Roles: admin

Request body (`application/json`, required): **CampaignCreate**

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `name` | string | yes | minLength=1, maxLength=200 |  |
| `type` | string | no | default=survey |  |
| `start_date` | string (date) or null | no |  |  |
| `end_date` | string (date) or null | no |  |  |
| `work_start_time` | string (time) or null | no |  |  |
| `work_end_time` | string (time) or null | no |  |  |
| `timezone` | string | no | default=Africa/Lagos |  |
| `config` | object | no | default={} |  |

| Status | Meaning | Body |
|---|---|---|
| 201 | Successful Response | CampaignOut |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### GET `/api/v1/campaigns/config/defaults`

**Config Defaults** — Built-in settings every campaign starts from (its config only stores changes).

- Source: `backend/app/api/v1/campaigns.py:39` (`config_defaults`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | object |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### PATCH `/api/v1/campaigns/{campaign_id}`

**Update Campaign**

- Source: `backend/app/api/v1/campaigns.py:55` (`update_campaign`)
- Authentication: Bearer access token (JWT) · Roles: admin

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `campaign_id` | path | string (uuid) | yes |  |  |

Request body (`application/json`, required): **CampaignUpdate**

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `name` | string or null | no | minLength=1, maxLength=200 |  |
| `type` | string or null | no |  |  |
| `start_date` | string (date) or null | no |  |  |
| `end_date` | string (date) or null | no |  |  |
| `work_start_time` | string (time) or null | no |  |  |
| `work_end_time` | string (time) or null | no |  |  |
| `timezone` | string or null | no |  |  |
| `is_active` | boolean or null | no |  |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | CampaignOut |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### GET `/api/v1/campaigns/{campaign_id}/config`

**Get Config**

- Source: `backend/app/api/v1/campaigns.py:79` (`get_config`)
- Authentication: Bearer access token (JWT) · Roles: any signed-in user

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `campaign_id` | path | string (uuid) | yes |  |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | CampaignConfigOut |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |

### PUT `/api/v1/campaigns/{campaign_id}/config`

**Put Config**

- Source: `backend/app/api/v1/campaigns.py:89` (`put_config`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager
- Notes: can also return 403 from checks inside the function

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `campaign_id` | path | string (uuid) | yes |  |  |

Request body (`application/json`, required): **object**


| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | CampaignConfigOut |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

## dashboard

### GET `/api/v1/analytics/coverage`

**Coverage** — Visited vs not-visited points per area, and which collectors were supervised.

- Source: `backend/app/api/v1/analytics.py:451` (`coverage`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager, supervisor
- Notes: geographic/team scope applied

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `date_from` | query | string (date) | yes |  |  |
| `date_to` | query | string (date) | yes |  |  |
| `level` | query | AreaLevel | no | default=ward |  |
| `campaign_id` | query | string (uuid) or null | no |  |  |
| `team_id` | query | string (uuid) or null | no |  |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | CoverageOut |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### GET `/api/v1/analytics/device-usage`

**Device Usage** — Battery drain and mobile data per collector, from the phones' end-of-shift reports.

- Source: `backend/app/api/v1/analytics.py:575` (`device_usage`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager, supervisor

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `date_from` | query | string (date) | yes |  |  |
| `date_to` | query | string (date) | yes |  |  |
| `team_id` | query | string (uuid) or null | no |  |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | DeviceUsageOut |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### GET `/api/v1/analytics/team`

**Team Overview**

- Source: `backend/app/api/v1/analytics.py:222` (`team_overview`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager, supervisor

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `date_from` | query | string (date) | yes |  |  |
| `date_to` | query | string (date) | yes |  |  |
| `team_id` | query | string (uuid) or null | no |  |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | TeamOverviewOut |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### GET `/api/v1/map/areas.geojson`

**Areas Geojson** — Area boundaries at one level, simplified (~30 m) for the map.

- Source: `backend/app/api/v1/analytics.py:87` (`areas_geojson`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager, supervisor
- Notes: geographic/team scope applied

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `level` | query | AreaLevel | no | default=ward |  |
| `tolerance` | query | number | no | minimum=0, maximum=0.01, default=0.0003 | simplification, degrees |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | object |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### GET `/api/v1/map/points.geojson`

**Points Geojson** — Visit points with their assignment status and collector, for colouring the map.

- Source: `backend/app/api/v1/analytics.py:128` (`points_geojson`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager, supervisor
- Notes: geographic/team scope applied

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `campaign_id` | query | string (uuid) or null | no |  |  |
| `team_id` | query | string (uuid) or null | no |  |  |
| `limit` | query | integer | no | minimum=1, maximum=50000, default=20000 |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | object |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

## devices

### GET `/api/v1/devices`

**List Devices**

- Source: `backend/app/api/v1/devices.py:67` (`list_devices`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager, supervisor

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | array of DeviceOut |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### POST `/api/v1/devices/status`

**Device Status** — No sign-in needed: a blocked phone's sessions are revoked, yet it must learn to wipe.

- Source: `backend/app/api/v1/devices.py:144` (`device_status`)
- Authentication: none (public)

Request body (`application/json`, required): **StatusIn**

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `device_id` | string (uuid) | yes |  |  |
| `wiped` | boolean | no | default=False | the phone reports it has erased itself |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | StatusOut |
| 422 | Validation Error | HTTPValidationError |

### POST `/api/v1/devices/{device_id}/block`

**Block Device**

- Source: `backend/app/api/v1/devices.py:100` (`block_device`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager, supervisor

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `device_id` | path | string (uuid) | yes |  |  |

Request body (`application/json`, required): **BlockIn**

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `reason` | string | yes | minLength=3, maxLength=300 |  |
| `wipe` | boolean | no | default=False | erase the phone's local data at its next contact |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | DeviceOut |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### POST `/api/v1/devices/{device_id}/unblock`

**Unblock Device**

- Source: `backend/app/api/v1/devices.py:125` (`unblock_device`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager, supervisor

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `device_id` | path | string (uuid) | yes |  |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | DeviceOut |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

## exports

### GET `/api/v1/exports/{kind}`

**Export**

- Source: `backend/app/api/v1/exports.py:96` (`export`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager, supervisor
- Notes: geographic/team scope applied

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `kind` | path | string (submissions/stops/flags/points/tracks) | yes |  |  |
| `date_from` | query | string (date) | yes |  |  |
| `date_to` | query | string (date) | yes |  |  |
| `format` | query | string (csv/xlsx/geojson) | no | default=csv |  |
| `team_id` | query | string (uuid) or null | no |  |  |
| `area_id` | query | string (uuid) or null | no |  |  |
| `campaign_id` | query | string (uuid) or null | no |  |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | — |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

## flags

### GET `/api/v1/backchecks`

**List Backchecks**

- Source: `backend/app/api/v1/flags.py:611` (`list_backchecks`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager, supervisor

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `status` | query | BackcheckStatus or null | no |  |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | array of BackcheckOut |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### GET `/api/v1/flags`

**List Flags**

- Source: `backend/app/api/v1/flags.py:230` (`list_flags`)
- Authentication: Bearer access token (JWT) · Roles: any signed-in user

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `status` | query | array of FlagStatus or null | no |  |  |
| `severity` | query | array of Severity or null | no |  |  |
| `rule_id` | query | string or null | no |  |  |
| `collector_id` | query | string (uuid) or null | no |  |  |
| `date_from` | query | string (date) or null | no |  |  |
| `date_to` | query | string (date) or null | no |  |  |
| `escalated` | query | boolean or null | no |  |  |
| `limit` | query | integer | no | minimum=1, maximum=500, default=100 |  |
| `offset` | query | integer | no | minimum=0, default=0 |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | FlagPage |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |

### GET `/api/v1/flags/{flag_id}`

**Get Flag**

- Source: `backend/app/api/v1/flags.py:280` (`get_flag`)
- Authentication: Bearer access token (JWT) · Roles: any signed-in user

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `flag_id` | path | string (uuid) | yes |  |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | FlagOut |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |

### POST `/api/v1/flags/{flag_id}/actions`

**Act On Flag**

- Source: `backend/app/api/v1/flags.py:286` (`act_on_flag`)
- Authentication: Bearer access token (JWT) · Roles: any signed-in user
- Notes: can also return 403 from checks inside the function

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `flag_id` | path | string (uuid) | yes |  |  |

Request body (`application/json`, required): **ActionIn**

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `action` | string (acknowledge/note/call/message/request_explanation/revisit/backcheck/escalate/resolve/dismiss/reopen/reply) | yes |  |  |
| `comment` | string or null | no | maxLength=2000 |  |
| `assignee_id` | string (uuid) or null | no |  | backcheck: who does the re-interview |
| `visit_point_id` | string (uuid) or null | no |  | backcheck/revisit when the flag isn't about one point |
| `phone` | string or null | no | maxLength=32 | call: number dialled |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | FlagOut |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |

### GET `/api/v1/messages`

**List Messages**

- Source: `backend/app/api/v1/flags.py:532` (`list_messages`)
- Authentication: Bearer access token (JWT) · Roles: any signed-in user

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | array of MessageOut |
| 401 | Not authenticated / invalid token | `{detail}` |

### POST `/api/v1/messages`

**Send Message**

- Source: `backend/app/api/v1/flags.py:539` (`send_message`)
- Authentication: Bearer access token (JWT) · Roles: any signed-in user
- Notes: can also return 403 from checks inside the function

Request body (`application/json`, required): **MessageIn**

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `body` | string | yes | minLength=1, maxLength=2000 |  |
| `recipient_id` | string (uuid) or null | no |  |  |
| `team_id` | string (uuid) or null | no |  | Send to the whole team (broadcast) |

| Status | Meaning | Body |
|---|---|---|
| 201 | Successful Response | MessageOut |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |

### POST `/api/v1/messages/{message_id}/read`

**Mark Read**

- Source: `backend/app/api/v1/flags.py:600` (`mark_read`)
- Authentication: Bearer access token (JWT) · Roles: any signed-in user

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `message_id` | path | string (uuid) | yes |  |  |

| Status | Meaning | Body |
|---|---|---|
| 204 | Successful Response | — |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |

### GET `/api/v1/risk`

**Risk List** — Collectors in scope for a day, highest risk first.

- Source: `backend/app/api/v1/flags.py:448` (`risk_list`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager, supervisor
- Notes: geographic/team scope applied

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `date` | query | string (date) | yes |  |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | array of RiskRow |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

## form data

### GET `/api/v1/api-tokens`

**List Tokens**

- Source: `backend/app/api/v1/form_data.py:427` (`list_tokens`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager, supervisor

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | array of app__api__v1__form_data__TokenOut |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### POST `/api/v1/api-tokens`

**Create Token**

- Source: `backend/app/api/v1/form_data.py:436` (`create_token`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager, supervisor

Request body (`application/json`, required): **TokenIn**

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `name` | string | yes | minLength=1, maxLength=100 |  |
| `expires_days` | integer or null | no | default=365, minimum=1.0, maximum=3650.0 |  |

| Status | Meaning | Body |
|---|---|---|
| 201 | Successful Response | TokenCreated |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### DELETE `/api/v1/api-tokens/{token_id}`

**Revoke Token**

- Source: `backend/app/api/v1/form_data.py:454` (`revoke_token`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager, supervisor

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `token_id` | path | string (uuid) | yes |  |  |

| Status | Meaning | Body |
|---|---|---|
| 204 | Successful Response | — |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### GET `/api/v1/feeds/forms`

**Feed Forms** — Forms you can pull, with their feed paths.

- Source: `backend/app/api/v1/form_data.py:501` (`feed_forms`)
- Authentication: Data token (rgh_…) via ?token=, Basic or Bearer · Roles: admin, manager, supervisor

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `token` | query | string or null | no |  |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | array of object |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### GET `/api/v1/feeds/forms/{form_id}.csv`

**Feed Form Csv**

- Source: `backend/app/api/v1/form_data.py:514` (`feed_form_csv`)
- Authentication: Data token (rgh_…) via ?token=, Basic or Bearer · Roles: admin, manager, supervisor

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `form_id` | path | string (uuid) | yes |  |  |
| `labels` | query | boolean | no | default=False |  |
| `token` | query | string or null | no |  |  |
| `date_from` | query | string (date) or null | no |  |  |
| `date_to` | query | string (date) or null | no |  |  |
| `team_id` | query | string (uuid) or null | no |  |  |
| `collector_id` | query | string (uuid) or null | no |  |  |
| `filters` | query | string or null | no |  |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | — |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### GET `/api/v1/feeds/forms/{form_id}.json`

**Feed Form Json**

- Source: `backend/app/api/v1/form_data.py:528` (`feed_form_json`)
- Authentication: Data token (rgh_…) via ?token=, Basic or Bearer · Roles: admin, manager, supervisor

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `form_id` | path | string (uuid) | yes |  |  |
| `labels` | query | boolean | no | default=False |  |
| `token` | query | string or null | no |  |  |
| `date_from` | query | string (date) or null | no |  |  |
| `date_to` | query | string (date) or null | no |  |  |
| `team_id` | query | string (uuid) or null | no |  |  |
| `collector_id` | query | string (uuid) or null | no |  |  |
| `filters` | query | string or null | no |  |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | array of object |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### GET `/api/v1/feeds/kpis.csv`

**Feed Kpis Csv** — One row per KPI and group (breakdown), plus an 'All' row per KPI.

- Source: `backend/app/api/v1/form_data.py:561` (`feed_kpis_csv`)
- Authentication: Data token (rgh_…) via ?token=, Basic or Bearer · Roles: admin, manager, supervisor

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `campaign_id` | query | string (uuid) or null | no |  |  |
| `token` | query | string or null | no |  |  |
| `date_from` | query | string (date) or null | no |  |  |
| `date_to` | query | string (date) or null | no |  |  |
| `team_id` | query | string (uuid) or null | no |  |  |
| `collector_id` | query | string (uuid) or null | no |  |  |
| `filters` | query | string or null | no |  |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | — |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### GET `/api/v1/feeds/kpis.json`

**Feed Kpis**

- Source: `backend/app/api/v1/form_data.py:554` (`feed_kpis`)
- Authentication: Data token (rgh_…) via ?token=, Basic or Bearer · Roles: admin, manager, supervisor

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `campaign_id` | query | string (uuid) or null | no |  |  |
| `token` | query | string or null | no |  |  |
| `date_from` | query | string (date) or null | no |  |  |
| `date_to` | query | string (date) or null | no |  |  |
| `team_id` | query | string (uuid) or null | no |  |  |
| `collector_id` | query | string (uuid) or null | no |  |  |
| `filters` | query | string or null | no |  |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | array of object |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### GET `/api/v1/form-data/forms`

**List Forms**

- Source: `backend/app/api/v1/form_data.py:98` (`list_forms`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager, supervisor

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `campaign_id` | query | string (uuid) or null | no |  |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | array of FormItem |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### GET `/api/v1/form-data/{form_id}/export`

**Export Form**

- Source: `backend/app/api/v1/form_data.py:209` (`export_form`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager, supervisor

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `form_id` | path | string (uuid) | yes |  |  |
| `format` | query | string (csv/xlsx/geojson) | no | default=xlsx |  |
| `labels` | query | boolean | no | default=False |  |
| `date_from` | query | string (date) or null | no |  |  |
| `date_to` | query | string (date) or null | no |  |  |
| `team_id` | query | string (uuid) or null | no |  |  |
| `collector_id` | query | string (uuid) or null | no |  |  |
| `filters` | query | string or null | no |  |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | — |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### GET `/api/v1/form-data/{form_id}/fields`

**Form Fields**

- Source: `backend/app/api/v1/form_data.py:125` (`form_fields`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager, supervisor

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `form_id` | path | string (uuid) | yes |  |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | object |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### GET `/api/v1/form-data/{form_id}/submissions`

**Form Submissions**

- Source: `backend/app/api/v1/form_data.py:140` (`form_submissions`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager, supervisor

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `form_id` | path | string (uuid) | yes |  |  |
| `q` | query | string or null | no |  |  |
| `offset` | query | integer | no | minimum=0, default=0 |  |
| `limit` | query | integer | no | minimum=1, maximum=500, default=50 |  |
| `date_from` | query | string (date) or null | no |  |  |
| `date_to` | query | string (date) or null | no |  |  |
| `team_id` | query | string (uuid) or null | no |  |  |
| `collector_id` | query | string (uuid) or null | no |  |  |
| `filters` | query | string or null | no |  |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | object |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### GET `/api/v1/form-data/{form_id}/summary`

**Form Summary**

- Source: `backend/app/api/v1/form_data.py:131` (`form_summary`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager, supervisor

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `form_id` | path | string (uuid) | yes |  |  |
| `date_from` | query | string (date) or null | no |  |  |
| `date_to` | query | string (date) or null | no |  |  |
| `team_id` | query | string (uuid) or null | no |  |  |
| `collector_id` | query | string (uuid) or null | no |  |  |
| `filters` | query | string or null | no |  |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | object |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### GET `/api/v1/kpis`

**List Kpis**

- Source: `backend/app/api/v1/form_data.py:289` (`list_kpis`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager, supervisor

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `campaign_id` | query | string (uuid) or null | no |  |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | array of KpiOut |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### POST `/api/v1/kpis`

**Create Kpi**

- Source: `backend/app/api/v1/form_data.py:294` (`create_kpi`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager, supervisor
- Notes: can also return 403 from checks inside the function

Request body (`application/json`, required): **KpiIn**

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `form_id` | string (uuid) | yes |  |  |
| `name` | string | yes | minLength=1, maxLength=200 |  |
| `description` | string or null | no | maxLength=1000 |  |
| `agg` | string (count/sum/avg/min/max/median/distinct/percent) | yes |  |  |
| `field` | string or null | no | maxLength=200 |  |
| `filters` | array of Condition | no | default=[] |  |
| `numerator` | array of Condition | no | default=[] |  |
| `target` | number or null | no |  |  |
| `higher_is_better` | boolean | no | default=True |  |
| `unit` | string or null | no | maxLength=20 |  |
| `breakdown` | string (team/collector/day/area) | no | default=team |  |
| `position` | integer | no | default=0 |  |

| Status | Meaning | Body |
|---|---|---|
| 201 | Successful Response | KpiOut |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### POST `/api/v1/kpis/preview`

**Kpi Preview** — Value of a KPI that is not saved yet, while it is being built.

- Source: `backend/app/api/v1/form_data.py:391` (`kpi_preview`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager, supervisor

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `date_from` | query | string (date) or null | no |  |  |
| `date_to` | query | string (date) or null | no |  |  |
| `team_id` | query | string (uuid) or null | no |  |  |
| `collector_id` | query | string (uuid) or null | no |  |  |
| `filters` | query | string or null | no |  |  |

Request body (`application/json`, required): **KpiIn**

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `form_id` | string (uuid) | yes |  |  |
| `name` | string | yes | minLength=1, maxLength=200 |  |
| `description` | string or null | no | maxLength=1000 |  |
| `agg` | string (count/sum/avg/min/max/median/distinct/percent) | yes |  |  |
| `field` | string or null | no | maxLength=200 |  |
| `filters` | array of Condition | no | default=[] |  |
| `numerator` | array of Condition | no | default=[] |  |
| `target` | number or null | no |  |  |
| `higher_is_better` | boolean | no | default=True |  |
| `unit` | string or null | no | maxLength=20 |  |
| `breakdown` | string (team/collector/day/area) | no | default=team |  |
| `position` | integer | no | default=0 |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | object |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### GET `/api/v1/kpis/values`

**Kpi Values**

- Source: `backend/app/api/v1/form_data.py:384` (`kpi_values`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager, supervisor

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `campaign_id` | query | string (uuid) or null | no |  |  |
| `date_from` | query | string (date) or null | no |  |  |
| `date_to` | query | string (date) or null | no |  |  |
| `team_id` | query | string (uuid) or null | no |  |  |
| `collector_id` | query | string (uuid) or null | no |  |  |
| `filters` | query | string or null | no |  |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | array of object |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### DELETE `/api/v1/kpis/{kpi_id}`

**Delete Kpi**

- Source: `backend/app/api/v1/form_data.py:340` (`delete_kpi`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager, supervisor
- Notes: can also return 403 from checks inside the function

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `kpi_id` | path | string (uuid) | yes |  |  |

| Status | Meaning | Body |
|---|---|---|
| 204 | Successful Response | — |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### PUT `/api/v1/kpis/{kpi_id}`

**Update Kpi**

- Source: `backend/app/api/v1/form_data.py:324` (`update_kpi`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager, supervisor
- Notes: can also return 403 from checks inside the function

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `kpi_id` | path | string (uuid) | yes |  |  |

Request body (`application/json`, required): **KpiIn**

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `form_id` | string (uuid) | yes |  |  |
| `name` | string | yes | minLength=1, maxLength=200 |  |
| `description` | string or null | no | maxLength=1000 |  |
| `agg` | string (count/sum/avg/min/max/median/distinct/percent) | yes |  |  |
| `field` | string or null | no | maxLength=200 |  |
| `filters` | array of Condition | no | default=[] |  |
| `numerator` | array of Condition | no | default=[] |  |
| `target` | number or null | no |  |  |
| `higher_is_better` | boolean | no | default=True |  |
| `unit` | string or null | no | maxLength=20 |  |
| `breakdown` | string (team/collector/day/area) | no | default=team |  |
| `position` | integer | no | default=0 |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | KpiOut |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

## forms

### GET `/api/v1/forms`

**List Forms**

- Source: `backend/app/api/v1/forms.py:134` (`list_forms`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager, supervisor

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `campaign_id` | query | string (uuid) or null | no |  |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | array of FormVersionOut |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### POST `/api/v1/forms`

**Upload Form** — Upload an XLSForm (.xlsx). Re-uploading with a higher version publishes a new version.

- Source: `backend/app/api/v1/forms.py:97` (`upload_form`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager

Request body (`multipart/form-data`, required): **Body_upload_form_api_v1_forms_post**

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `file` | string | yes |  |  |
| `campaign_id` | string (uuid) | yes |  |  |
| `kind` | FormKind | no | default=survey |  |

| Status | Meaning | Body |
|---|---|---|
| 201 | Successful Response | FormVersionOut |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### GET `/api/v1/forms/all`

**List All Forms** — Every form (active or not) with its version history, for the admin screens.

- Source: `backend/app/api/v1/forms.py:158` (`list_all_forms`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `campaign_id` | query | string (uuid) or null | no |  |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | array of FormOut |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### POST `/api/v1/forms/check`

**Check Form** — Compile an XLSForm and show what would be published, without saving anything.

- Source: `backend/app/api/v1/forms.py:194` (`check_form`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager

Request body (`multipart/form-data`, required): **Body_check_form_api_v1_forms_check_post**

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `file` | string | yes |  |  |
| `campaign_id` | string (uuid) | yes |  |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | FormCheckOut |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### GET `/api/v1/forms/versions/{version_id}`

**Get Version**

- Source: `backend/app/api/v1/forms.py:239` (`get_version`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager, supervisor

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `version_id` | path | string (uuid) | yes |  |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | FormVersionOut |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### GET `/api/v1/forms/versions/{version_id}/xlsform`

**Download Xlsform**

- Source: `backend/app/api/v1/forms.py:269` (`download_xlsform`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager, supervisor

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `version_id` | path | string (uuid) | yes |  |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | — |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### PATCH `/api/v1/forms/{form_id}`

**Update Form** — Switch a form off (phones stop offering it at their next sync) or back on.

- Source: `backend/app/api/v1/forms.py:252` (`update_form`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `form_id` | path | string (uuid) | yes |  |  |

Request body (`application/json`, required): **FormUpdate**

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `is_active` | boolean | yes |  |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | FormOut |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

## integrations

### GET `/api/v1/integrations`

**List Integrations**

- Source: `backend/app/api/v1/integrations.py:48` (`list_integrations`)
- Authentication: Bearer access token (JWT) · Roles: admin

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | array of ConnectorStatus |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### GET `/api/v1/integrations/dhis2/preview`

**Dhis2 Preview** — What would be sent for one day — for the mapped areas, or all LGAs if none are mapped yet.

- Source: `backend/app/api/v1/integrations.py:109` (`dhis2_preview`)
- Authentication: Bearer access token (JWT) · Roles: admin

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `campaign_id` | query | string (uuid) | yes |  |  |
| `date` | query | string (date) or null | no |  |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | array of PreviewRow |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### POST `/api/v1/integrations/{name}/run`

**Run Now**

- Source: `backend/app/api/v1/integrations.py:80` (`run_now`)
- Authentication: Bearer access token (JWT) · Roles: admin

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `name` | path | string | yes |  |  |
| `campaign_id` | query | string (uuid) | yes |  |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | array of object |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

## live

### POST `/api/v1/assignments/reassign`

**Reassign** — Move open points to another collector of the same team. Only points nobody has started are moved; anything with data stays with whoever collected it. The old collector's phone drops the point at its next sync, the new collector's phone picks it up.

- Source: `backend/app/api/v1/live.py:447` (`reassign`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager, supervisor

Request body (`application/json`, required): **ReassignIn**

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `assignment_ids` | array of string (uuid) | yes | maxItems=500, minItems=1 |  |
| `to_collector_id` | string (uuid) | yes |  |  |
| `reason` | string or null | no | maxLength=500 |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | ReassignOut |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### POST `/api/v1/devices/push-token`

**Register Push Token**

- Source: `backend/app/api/v1/live.py:519` (`register_push_token`)
- Authentication: Bearer access token (JWT) · Roles: any signed-in user

Request body (`application/json`, required): **PushTokenIn**

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `device_id` | string (uuid) | yes |  |  |
| `token` | string or null | no | maxLength=300 | null to unregister |

| Status | Meaning | Body |
|---|---|---|
| 204 | Successful Response | — |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |

### POST `/api/v1/heartbeat`

**Heartbeat**

- Source: `backend/app/api/v1/live.py:87` (`heartbeat`)
- Authentication: Bearer access token (JWT) · Roles: any signed-in user

Request body (`application/json`, required): **HeartbeatIn**

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `device_id` | string (uuid) | yes |  |  |
| `recorded_at` | string (date-time) | yes |  |  |
| `lat` | number or null | no | minimum=-90.0, maximum=90.0 |  |
| `lon` | number or null | no | minimum=-180.0, maximum=180.0 |  |
| `accuracy_m` | number or null | no | minimum=0.0 |  |
| `battery_pct` | integer or null | no | minimum=0.0, maximum=100.0 |  |
| `shift_active` | boolean | no | default=False |  |
| `pending_count` | integer | no | minimum=0.0, default=0 |  |
| `app_version` | string or null | no | maxLength=20 |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | HeartbeatOut |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |

### GET `/api/v1/me/relay-key`

**Relay Key** — Created on first request and stable afterwards (bundles sealed offline stay valid).

- Source: `backend/app/api/v1/live.py:546` (`relay_key`)
- Authentication: Bearer access token (JWT) · Roles: any signed-in user

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | RelayKeyOut |
| 401 | Not authenticated / invalid token | `{detail}` |

### GET `/api/v1/team/assignments`

**Team Assignments**

- Source: `backend/app/api/v1/live.py:407` (`team_assignments`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager, supervisor

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `collector_id` | query | string (uuid) | yes |  |  |
| `open_only` | query | boolean | no | default=True |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | array of TeamAssignmentOut |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### GET `/api/v1/team/live`

**Team Live**

- Source: `backend/app/api/v1/live.py:210` (`team_live`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager, supervisor

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `team_id` | query | string (uuid) or null | no |  |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | TeamLiveOut |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

## routing

### GET `/api/v1/map/style.json`

**Map Style** — MapLibre style for the self-hosted FCT map (used online and for offline downloads). 404 until the routing-data workflow has produced the tiles; the app then falls back to OpenStreetMap's online tiles.

- Source: `backend/app/api/v1/routes.py:194` (`map_style`)
- Authentication: none (public)

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | object |

### GET `/api/v1/routes/between`

**Route Between** — Walking route between two positions (a supervisor going to a collector).

- Source: `backend/app/api/v1/routes.py:228` (`route_between`)
- Authentication: Bearer access token (JWT) · Roles: any signed-in user

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `lat` | query | number | yes | minimum=-90, maximum=90 |  |
| `lon` | query | number | yes | minimum=-180, maximum=180 |  |
| `to_lat` | query | number | yes | minimum=-90, maximum=90 |  |
| `to_lon` | query | number | yes | minimum=-180, maximum=180 |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | RouteOut |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |

### POST `/api/v1/routes/day-plan`

**Day Plan**

- Source: `backend/app/api/v1/routes.py:101` (`day_plan`)
- Authentication: Bearer access token (JWT) · Roles: any signed-in user

Request body (`application/json`, required): **DayPlanIn**

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `lat` | number | yes | minimum=-90.0, maximum=90.0 |  |
| `lon` | number | yes | minimum=-180.0, maximum=180.0 |  |
| `return_to_start` | boolean or null | no |  |  |
| `assignment_ids` | array of string (uuid) or null | no |  | Default: all open assignments |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | DayPlanOut |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |

### GET `/api/v1/routes/to`

**Walking Route**

- Source: `backend/app/api/v1/routes.py:73` (`walking_route`)
- Authentication: Bearer access token (JWT) · Roles: any signed-in user

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `visit_point_id` | query | string (uuid) | yes |  |  |
| `lat` | query | number | yes | minimum=-90, maximum=90 |  |
| `lon` | query | number | yes | minimum=-180, maximum=180 |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | RouteOut |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |

## sync

### POST `/api/v1/submissions/{submission_id}/media`

**Upload Media**

- Source: `backend/app/api/v1/sync.py:709` (`upload_media`)
- Authentication: Bearer access token (JWT) · Roles: any signed-in user

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `submission_id` | path | string (uuid) | yes |  |  |

Request body (`multipart/form-data`, required): **Body_upload_media_api_v1_submissions__submission_id__media_post**

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `file` | string | yes |  |  |
| `field_name` | string | yes |  |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | MediaOut |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |

### GET `/api/v1/sync/pull`

**Pull** — Full snapshot. Sends an ETag; a phone that sends it back gets 304 when nothing changed, which saves most of the data of the 5-minute automatic syncs.

- Source: `backend/app/api/v1/sync.py:157` (`pull`)
- Authentication: Bearer access token (JWT) · Roles: any signed-in user

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | SyncPullOut |
| 304 | Nothing changed since the ETag in If-None-Match | — |
| 401 | Not authenticated / invalid token | `{detail}` |

### POST `/api/v1/sync/push`

**Push**

- Source: `backend/app/api/v1/sync.py:571` (`push`)
- Authentication: Bearer access token (JWT) · Roles: any signed-in user

Request body (`application/json`, required): **SyncPushIn**

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `device` | DeviceIn | yes |  |  |
| `device_time` | string (date-time) | yes |  |  |
| `shifts` | array of ShiftIn | no | default=[] |  |
| `submissions` | array of SubmissionIn | no | default=[] |  |
| `assignment_updates` | array of AssignmentUpdateIn | no | default=[] |  |
| `gps_points` | array of GpsPointIn | no | default=[] |  |
| `device_events` | array of DeviceEventIn | no | default=[] |  |
| `messages` | array of PhoneMessageIn | no | default=[] |  |
| `flag_replies` | array of FlagReplyIn | no | default=[] |  |
| `relays` | array of RelayIn | no | maxItems=20, default=[] |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | SyncPushOut |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |

## system

### GET `/health`

**Health**

- Source: `backend/app/main.py` (`health`)
- Authentication: none (public)

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | object |

### GET `/version`

**Version**

- Source: `backend/app/main.py` (`version`)
- Authentication: none (public)

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | object |

## teams

### GET `/api/v1/teams`

**List Teams**

- Source: `backend/app/api/v1/teams.py:45` (`list_teams`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager, supervisor
- Notes: geographic/team scope applied

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `campaign_id` | query | string (uuid) or null | no |  |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | array of TeamOut |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### POST `/api/v1/teams`

**Create Team**

- Source: `backend/app/api/v1/teams.py:58` (`create_team`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager

Request body (`application/json`, required): **TeamCreate**

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `campaign_id` | string (uuid) | yes |  |  |
| `name` | string | yes | minLength=1, maxLength=200 |  |
| `admin_area_id` | string (uuid) | yes |  |  |

| Status | Meaning | Body |
|---|---|---|
| 201 | Successful Response | TeamOut |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### GET `/api/v1/teams/{team_id}`

**Get Team**

- Source: `backend/app/api/v1/teams.py:74` (`get_team`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager, supervisor

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `team_id` | path | string (uuid) | yes |  |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | TeamOut |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### PATCH `/api/v1/teams/{team_id}`

**Update Team**

- Source: `backend/app/api/v1/teams.py:79` (`update_team`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `team_id` | path | string (uuid) | yes |  |  |

Request body (`application/json`, required): **TeamUpdate**

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `name` | string or null | no | minLength=1, maxLength=200 |  |
| `admin_area_id` | string (uuid) or null | no |  |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | TeamOut |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### POST `/api/v1/teams/{team_id}/members`

**Add Member**

- Source: `backend/app/api/v1/teams.py:113` (`add_member`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `team_id` | path | string (uuid) | yes |  |  |

Request body (`application/json`, required): **TeamMemberIn**

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `user_id` | string (uuid) | yes |  |  |
| `role_in_team` | TeamRole | yes |  |  |

| Status | Meaning | Body |
|---|---|---|
| 201 | Successful Response | TeamMemberOut |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### DELETE `/api/v1/teams/{team_id}/members/{user_id}`

**Remove Member**

- Source: `backend/app/api/v1/teams.py:160` (`remove_member`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `team_id` | path | string (uuid) | yes |  |  |
| `user_id` | path | string (uuid) | yes |  |  |

| Status | Meaning | Body |
|---|---|---|
| 204 | Successful Response | — |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

## tracking

### GET `/api/v1/collectors/{user_id}/day`

**Collector Day**

- Source: `backend/app/api/v1/collectors.py:55` (`collector_day`)
- Authentication: Bearer access token (JWT) · Roles: any signed-in user

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `user_id` | path | string (uuid) | yes |  |  |
| `date` | query | string (date) | yes |  |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | CollectorDayOut |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |

### POST `/api/v1/collectors/{user_id}/day/recompute`

**Recompute Day**

- Source: `backend/app/api/v1/collectors.py:185` (`recompute_day`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `user_id` | path | string (uuid) | yes |  |  |
| `date` | query | string (date) | yes |  |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | DaySummaryOut |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### POST `/api/v1/me/consent`

**Record Consent**

- Source: `backend/app/api/v1/collectors.py:195` (`record_consent`)
- Authentication: Bearer access token (JWT) · Roles: any signed-in user

Request body (`application/json`, required): **ConsentIn**

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `notice_version` | string | yes | minLength=1, maxLength=20 |  |

| Status | Meaning | Body |
|---|---|---|
| 204 | Successful Response | — |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |

### GET `/api/v1/me/privacy`

**My Privacy** — The privacy notice for the user's campaign, and whether they accepted this version.

- Source: `backend/app/api/v1/collectors.py:211` (`my_privacy`)
- Authentication: Bearer access token (JWT) · Roles: any signed-in user

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | PrivacyOut |
| 401 | Not authenticated / invalid token | `{detail}` |

## users

### GET `/api/v1/users`

**List Users**

- Source: `backend/app/api/v1/users.py:83` (`list_users`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager, supervisor

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `role` | query | Role or null | no |  |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | array of UserOut |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### POST `/api/v1/users`

**Create User**

- Source: `backend/app/api/v1/users.py:91` (`create_user`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager
- Notes: geographic/team scope applied

Request body (`application/json`, required): **UserCreate**

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `username` | string | yes | minLength=3, maxLength=80, pattern=^[A-Za-z0-9_.\-]+$ |  |
| `full_name` | string | yes | minLength=1, maxLength=200 |  |
| `password` | string | yes | minLength=8, maxLength=200 |  |
| `role` | Role | yes |  |  |
| `phone` | string or null | no | maxLength=32 |  |
| `email` | string (email) or null | no |  |  |
| `language` | string | no | default=en |  |
| `area_ids` | array of string (uuid) | no | default=[] |  |
| `team_id` | string (uuid) or null | no |  |  |

| Status | Meaning | Body |
|---|---|---|
| 201 | Successful Response | UserOut |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### GET `/api/v1/users/{user_id}`

**Get User**

- Source: `backend/app/api/v1/users.py:134` (`get_user`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager, supervisor

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `user_id` | path | string (uuid) | yes |  |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | UserOut |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### PATCH `/api/v1/users/{user_id}`

**Update User**

- Source: `backend/app/api/v1/users.py:139` (`update_user`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `user_id` | path | string (uuid) | yes |  |  |

Request body (`application/json`, required): **UserUpdate**

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `full_name` | string or null | no | maxLength=200 |  |
| `phone` | string or null | no | maxLength=32 |  |
| `email` | string (email) or null | no |  |  |
| `status` | UserStatus or null | no |  |  |
| `language` | string or null | no |  |  |
| `area_ids` | array of string (uuid) or null | no |  |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | UserOut |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### POST `/api/v1/users/{user_id}/reset-password`

**Reset Password**

- Source: `backend/app/api/v1/users.py:165` (`reset_password`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `user_id` | path | string (uuid) | yes |  |  |

Request body (`application/json`, required): **PasswordReset**

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `new_password` | string | yes | minLength=8, maxLength=200 |  |

| Status | Meaning | Body |
|---|---|---|
| 204 | Successful Response | — |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

## visit points

### GET `/api/v1/me/assignments`

**My Assignments**

- Source: `backend/app/api/v1/visit_points.py:206` (`my_assignments`)
- Authentication: Bearer access token (JWT) · Roles: any signed-in user

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `planned_date` | query | string (date) or null | no |  |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | array of AssignmentOut |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |

### GET `/api/v1/visit-points`

**List Points**

- Source: `backend/app/api/v1/visit_points.py:68` (`list_points`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager, supervisor
- Notes: geographic/team scope applied

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `campaign_id` | query | string (uuid) or null | no |  |  |
| `admin_area_id` | query | string (uuid) or null | no |  |  |
| `type` | query | PointType or null | no |  |  |
| `bbox` | query | string or null | no |  | minLon,minLat,maxLon,maxLat |
| `limit` | query | integer | no | minimum=1, maximum=5000, default=500 |  |
| `offset` | query | integer | no | minimum=0, default=0 |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | VisitPointPage |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### POST `/api/v1/visit-points`

**Create Point** — Add one visit point (e.g. clicked on the map), optionally giving it to a collector.

- Source: `backend/app/api/v1/visit_points.py:308` (`create_point`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager

Request body (`application/json`, required): **PointIn**

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `campaign_id` | string (uuid) | yes |  |  |
| `name` | string | yes | minLength=1, maxLength=200 |  |
| `external_id` | string or null | no | maxLength=100 |  |
| `type` | PointType | no | default=household |  |
| `lat` | number | yes | minimum=-90.0, maximum=90.0 |  |
| `lon` | number | yes | minimum=-180.0, maximum=180.0 |  |
| `geofence_m` | integer or null | no | minimum=5.0, maximum=5000.0 |  |
| `priority` | integer | no | minimum=0.0, maximum=100.0, default=0 |  |
| `collector_id` | string (uuid) or null | no |  |  |
| `planned_date` | string (date) or null | no |  |  |

| Status | Meaning | Body |
|---|---|---|
| 201 | Successful Response | VisitPointOut |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### POST `/api/v1/visit-points/delete`

**Delete Points** — Remove points. Points a collector is visiting right now stay. Visits already made are kept in the records; open (not started) assignments are cancelled.

- Source: `backend/app/api/v1/visit_points.py:390` (`delete_points`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager
- Notes: geographic/team scope applied

Request body (`application/json`, required): **PointsDeleteIn**

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `visit_point_ids` | array of string (uuid) | yes | maxItems=5000, minItems=1 |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | PointsDeleteOut |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### POST `/api/v1/visit-points/import`

**Import Points** — Upload CSV, XLSX or GeoJSON. With dry_run=true nothing is saved; you get the report only.

- Source: `backend/app/api/v1/visit_points.py:166` (`import_points`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager

Request body (`multipart/form-data`, required): **Body_import_points_api_v1_visit_points_import_post**

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `file` | string | yes |  |  |
| `campaign_id` | string (uuid) | yes |  |  |
| `dry_run` | boolean | no | default=False |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | ImportReport |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### GET `/api/v1/visit-points/template.xlsx`

**Points Template** — An Excel template for uploading visit points.

- Source: `backend/app/api/v1/visit_points.py:120` (`points_template`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager, supervisor

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | — |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### GET `/api/v1/visit-points/{point_id}`

**Get Point**

- Source: `backend/app/api/v1/visit_points.py:158` (`get_point`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager, supervisor
- Notes: geographic/team scope applied

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `point_id` | path | string (uuid) | yes |  |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | VisitPointOut |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### PATCH `/api/v1/visit-points/{point_id}`

**Update Point**

- Source: `backend/app/api/v1/visit_points.py:358` (`update_point`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `point_id` | path | string (uuid) | yes |  |  |

Request body (`application/json`, required): **PointPatch**

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `name` | string or null | no | minLength=1, maxLength=200 |  |
| `type` | PointType or null | no |  |  |
| `lat` | number or null | no | minimum=-90.0, maximum=90.0 |  |
| `lon` | number or null | no | minimum=-180.0, maximum=180.0 |  |
| `geofence_m` | integer or null | no | minimum=5.0, maximum=5000.0 |  |
| `priority` | integer or null | no | minimum=0.0, maximum=100.0 |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | VisitPointOut |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

## work areas

### POST `/api/v1/assignments/bulk`

**Bulk Assign**

- Source: `backend/app/api/v1/work_areas.py:565` (`bulk_assign`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager, supervisor
- Notes: can also return 403 from checks inside the function

Request body (`application/json`, required): **BulkAssignIn**

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `collector_id` | string (uuid) | yes |  |  |
| `visit_point_ids` | array of string (uuid) | yes | maxItems=5000, minItems=1 |  |
| `planned_date` | string (date) or null | no |  |  |
| `move_from_others` | boolean | no | default=False |  |
| `note` | string or null | no | maxLength=500 |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | AssignResult |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### GET `/api/v1/assignments/overview`

**Overview** — Who has each visible point (visits only, newest per point).

- Source: `backend/app/api/v1/work_areas.py:530` (`overview`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager, supervisor
- Notes: geographic/team scope applied

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `campaign_id` | query | string (uuid) | yes |  |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | array of OverviewRow |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### POST `/api/v1/assignments/unassign`

**Bulk Unassign**

- Source: `backend/app/api/v1/work_areas.py:606` (`bulk_unassign`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager, supervisor
- Notes: can also return 403 from checks inside the function

Request body (`application/json`, required): **UnassignIn**

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `visit_point_ids` | array of string (uuid) | yes | maxItems=5000, minItems=1 |  |
| `collector_id` | string (uuid) or null | no |  |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | UnassignOut |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### GET `/api/v1/work-areas`

**List Areas**

- Source: `backend/app/api/v1/work_areas.py:232` (`list_areas`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager, supervisor
- Notes: geographic/team scope applied

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `campaign_id` | query | string (uuid) or null | no |  |  |
| `collector_id` | query | string (uuid) or null | no |  |  |
| `include_inactive` | query | boolean | no | default=False |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | array of WorkAreaOut |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### POST `/api/v1/work-areas`

**Create Area**

- Source: `backend/app/api/v1/work_areas.py:263` (`create_area`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager, supervisor
- Notes: can also return 403 from checks inside the function

Request body (`application/json`, required): **WorkAreaIn**

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `collector_id` | string (uuid) | yes |  |  |
| `campaign_id` | string (uuid) or null | no |  |  |
| `name` | string | yes | minLength=1, maxLength=200 |  |
| `geometry` | object | yes |  | GeoJSON Polygon or MultiPolygon (lon/lat) |
| `valid_from` | string (date) or null | no |  |  |
| `valid_to` | string (date) or null | no |  |  |
| `source` | string | no | pattern=^(drawn|phone)$, default=drawn |  |
| `replace_existing` | boolean | no | default=False | Switch off this collector's other areas |
| `assign_points` | boolean | no | default=False | Give the collector every point inside |
| `move_from_others` | boolean | no | default=False |  |
| `planned_date` | string (date) or null | no |  |  |

| Status | Meaning | Body |
|---|---|---|
| 201 | Successful Response | WorkAreaSaved |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### POST `/api/v1/work-areas/import`

**Import Areas** — One work area per polygon feature. Its collector comes from a column (username) or from `collector_id` for the whole file. Check first (dry_run=true), then import.

- Source: `backend/app/api/v1/work_areas.py:405` (`import_areas`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager, supervisor
- Notes: can also return 403 from checks inside the function

Request body (`multipart/form-data`, required): **Body_import_areas_api_v1_work_areas_import_post**

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `file` | string | yes |  |  |
| `campaign_id` | string (uuid) | yes |  |  |
| `collector_field` | string or null | no |  |  |
| `name_field` | string or null | no |  |  |
| `collector_id` | string (uuid) or null | no |  | Give every area to this collector |
| `assign_points` | boolean | no | default=False |  |
| `move_from_others` | boolean | no | default=False |  |
| `replace_existing` | boolean | no | default=False |  |
| `dry_run` | boolean | no | default=True |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | ImportOut |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### DELETE `/api/v1/work-areas/{area_id}`

**Delete Area**

- Source: `backend/app/api/v1/work_areas.py:346` (`delete_area`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager, supervisor
- Notes: can also return 403 from checks inside the function

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `area_id` | path | string (uuid) | yes |  |  |

| Status | Meaning | Body |
|---|---|---|
| 204 | Successful Response | — |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### PATCH `/api/v1/work-areas/{area_id}`

**Update Area**

- Source: `backend/app/api/v1/work_areas.py:317` (`update_area`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager, supervisor
- Notes: can also return 403 from checks inside the function

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `area_id` | path | string (uuid) | yes |  |  |

Request body (`application/json`, required): **WorkAreaPatch**

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `name` | string or null | no | minLength=1, maxLength=200 |  |
| `geometry` | object or null | no |  |  |
| `valid_from` | string (date) or null | no |  |  |
| `valid_to` | string (date) or null | no |  |  |
| `is_active` | boolean or null | no |  |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | WorkAreaOut |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

### POST `/api/v1/work-areas/{area_id}/assign-points`

**Assign Area Points**

- Source: `backend/app/api/v1/work_areas.py:362` (`assign_area_points`)
- Authentication: Bearer access token (JWT) · Roles: admin, manager, supervisor
- Notes: can also return 403 from checks inside the function

| Parameter | In | Type | Required | Rules | Description |
|---|---|---|---|---|---|
| `area_id` | path | string (uuid) | yes |  |  |

Request body (`application/json`, required): **AreaPointsIn**

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `planned_date` | string (date) or null | no |  |  |
| `move_from_others` | boolean | no | default=False |  |

| Status | Meaning | Body |
|---|---|---|
| 200 | Successful Response | AssignResult |
| 422 | Validation Error | HTTPValidationError |
| 401 | Not authenticated / invalid token | `{detail}` |
| 403 | Not allowed for your role | `{detail}` |

## Schemas

Fields of every request/response schema:

### ActionIn

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `action` | string (acknowledge/note/call/message/request_explanation/revisit/backcheck/escalate/resolve/dismiss/reopen/reply) | yes |  |  |
| `comment` | string or null | no | maxLength=2000 |  |
| `assignee_id` | string (uuid) or null | no |  | backcheck: who does the re-interview |
| `visit_point_id` | string (uuid) or null | no |  | backcheck/revisit when the flag isn't about one point |
| `phone` | string or null | no | maxLength=32 | call: number dialled |

### AdminAreaCreate

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `name` | string | yes | minLength=1, maxLength=200 |  |
| `code` | string | yes | minLength=1, maxLength=64 |  |
| `level` | AreaLevel | yes |  |  |
| `parent_id` | string (uuid) or null | no |  |  |
| `geometry` | object or null | no |  | GeoJSON Polygon or MultiPolygon (WGS84) |

### AdminAreaOut

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `id` | string (uuid) | yes |  |  |
| `parent_id` | string (uuid) or null | yes |  |  |
| `level` | AreaLevel | yes |  |  |
| `name` | string | yes |  |  |
| `code` | string | yes |  |  |

### AreaCoverage

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `id` | string (uuid) | yes |  |  |
| `name` | string | yes |  |  |
| `code` | string | yes |  |  |
| `level` | AreaLevel | yes |  |  |
| `points` | integer | yes |  |  |
| `assigned` | integer | yes |  |  |
| `done` | integer | yes |  |  |
| `not_found_or_refused` | integer | yes |  |  |
| `coverage_pct` | number | yes |  |  |

### AreaPointsIn

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `planned_date` | string (date) or null | no |  |  |
| `move_from_others` | boolean | no | default=False |  |

### AssignResult

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `created` | integer | no | default=0 |  |
| `moved` | integer | no | default=0 |  |
| `already` | integer | no | default=0 |  |
| `skipped` | array of object | no | default=[] |  |

### AssignmentOut

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `id` | string (uuid) | yes |  |  |
| `collector_id` | string (uuid) | yes |  |  |
| `planned_date` | string (date) or null | yes |  |  |
| `status` | AssignmentStatus | yes |  |  |
| `visit_point` | VisitPointOut | yes |  |  |
| `kind` | string | no | default=visit |  |
| `note` | string or null | no |  |  |

### AssignmentUpdateIn

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `id` | string (uuid) | yes |  | Client UUID of this status change (for idempotency) |
| `assignment_id` | string (uuid) | yes |  |  |
| `status` | AssignmentStatus | yes |  |  |
| `reason` | string or null | no | maxLength=500 |  |
| `changed_at` | string (date-time) | yes |  |  |

### AuditOut

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `id` | string (uuid) | yes |  |  |
| `created_at` | string (date-time) | yes |  |  |
| `action` | string | yes |  |  |
| `actor_id` | string (uuid) or null | yes |  |  |
| `actor_name` | string or null | yes |  |  |
| `entity` | string or null | yes |  |  |
| `entity_id` | string or null | yes |  |  |
| `entity_name` | string or null | yes |  |  |
| `details` | object | yes |  |  |
| `ip` | string or null | yes |  |  |

### AuditPage

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `total` | integer | yes |  |  |
| `items` | array of AuditOut | yes |  |  |
| `actions` | array of string | yes |  |  |

### BackcheckOut

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `id` | string (uuid) | yes |  |  |
| `visit_point_id` | string (uuid) | yes |  |  |
| `point_name` | string | yes |  |  |
| `original_collector_id` | string (uuid) | yes |  |  |
| `assigned_to` | string (uuid) | yes |  |  |
| `status` | BackcheckStatus | yes |  |  |
| `flag_id` | string (uuid) or null | yes |  |  |
| `match` | object | yes |  |  |
| `created_at` | string (date-time) | yes |  |  |
| `completed_at` | string (date-time) or null | yes |  |  |

### BlockIn

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `reason` | string | yes | minLength=3, maxLength=300 |  |
| `wipe` | boolean | no | default=False | erase the phone's local data at its next contact |

### Body_check_form_api_v1_forms_check_post

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `file` | string | yes |  |  |
| `campaign_id` | string (uuid) | yes |  |  |

### Body_import_areas_api_v1_admin_areas_import_post

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `file` | string | yes |  |  |
| `dry_run` | boolean | no | default=False |  |

### Body_import_areas_api_v1_work_areas_import_post

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `file` | string | yes |  |  |
| `campaign_id` | string (uuid) | yes |  |  |
| `collector_field` | string or null | no |  |  |
| `name_field` | string or null | no |  |  |
| `collector_id` | string (uuid) or null | no |  | Give every area to this collector |
| `assign_points` | boolean | no | default=False |  |
| `move_from_others` | boolean | no | default=False |  |
| `replace_existing` | boolean | no | default=False |  |
| `dry_run` | boolean | no | default=True |  |

### Body_import_points_api_v1_visit_points_import_post

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `file` | string | yes |  |  |
| `campaign_id` | string (uuid) | yes |  |  |
| `dry_run` | boolean | no | default=False |  |

### Body_upload_form_api_v1_forms_post

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `file` | string | yes |  |  |
| `campaign_id` | string (uuid) | yes |  |  |
| `kind` | FormKind | no | default=survey |  |

### Body_upload_media_api_v1_submissions__submission_id__media_post

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `file` | string | yes |  |  |
| `field_name` | string | yes |  |  |

### BulkAssignIn

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `collector_id` | string (uuid) | yes |  |  |
| `visit_point_ids` | array of string (uuid) | yes | maxItems=5000, minItems=1 |  |
| `planned_date` | string (date) or null | no |  |  |
| `move_from_others` | boolean | no | default=False |  |
| `note` | string or null | no | maxLength=500 |  |

### CampaignConfigOut

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `campaign_id` | string (uuid) | yes |  |  |
| `overrides` | object | yes |  |  |
| `effective` | object | yes |  |  |

### CampaignCreate

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `name` | string | yes | minLength=1, maxLength=200 |  |
| `type` | string | no | default=survey |  |
| `start_date` | string (date) or null | no |  |  |
| `end_date` | string (date) or null | no |  |  |
| `work_start_time` | string (time) or null | no |  |  |
| `work_end_time` | string (time) or null | no |  |  |
| `timezone` | string | no | default=Africa/Lagos |  |
| `config` | object | no | default={} |  |

### CampaignOut

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `id` | string (uuid) | yes |  |  |
| `name` | string | yes |  |  |
| `type` | string | yes |  |  |
| `start_date` | string (date) or null | yes |  |  |
| `end_date` | string (date) or null | yes |  |  |
| `work_start_time` | string (time) or null | yes |  |  |
| `work_end_time` | string (time) or null | yes |  |  |
| `timezone` | string | yes |  |  |
| `is_active` | boolean | yes |  |  |

### CampaignSyncOut

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `id` | string (uuid) | yes |  |  |
| `name` | string | yes |  |  |
| `config` | object | yes |  |  |

### CampaignUpdate

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `name` | string or null | no | minLength=1, maxLength=200 |  |
| `type` | string or null | no |  |  |
| `start_date` | string (date) or null | no |  |  |
| `end_date` | string (date) or null | no |  |  |
| `work_start_time` | string (time) or null | no |  |  |
| `work_end_time` | string (time) or null | no |  |  |
| `timezone` | string or null | no |  |  |
| `is_active` | boolean or null | no |  |  |

### CollectorDayOut

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `user` | UserOut | yes |  |  |
| `date` | string (date) | yes |  |  |
| `summary` | DaySummaryOut or null | yes |  |  |
| `stops` | array of StopOut | yes |  |  |
| `submissions` | array of DaySubmissionOut | yes |  |  |
| `events` | array of DeviceEventOut | yes |  |  |
| `track` | array of array of number | yes |  | [lon, lat, unix_seconds] simplified to ~10 m |
| `planned` | PlannedRouteOut or null | no |  | Latest route plan the collector made that day |

### CollectorStats

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `id` | string (uuid) | yes |  |  |
| `full_name` | string | yes |  |  |
| `username` | string | yes |  |  |
| `team_id` | string (uuid) | yes |  |  |
| `team_name` | string | yes |  |  |
| `assigned` | integer | yes |  |  |
| `done` | integer | yes |  |  |
| `coverage_pct` | number | yes |  |  |
| `days_worked` | integer | yes |  |  |
| `submissions` | integer | yes |  |  |
| `median_interview_s` | integer or null | yes |  |  |
| `avg_dwell_at_points_s` | integer or null | yes |  |  |
| `distance_km` | number | yes |  |  |
| `flags` | integer | yes |  |  |
| `high_flags` | integer | yes |  |  |
| `flags_per_100` | number or null | yes |  | flags per 100 submissions |
| `avg_risk` | number | yes |  |  |
| `max_risk` | integer | yes |  |  |
| `spot_checks` | integer | yes |  | supervision checklists about this collector |
| `last_spot_check` | string (date-time) or null | yes |  |  |

### Condition

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `field` | string | yes | minLength=1, maxLength=200 |  |
| `op` | string (eq/ne/gt/gte/lt/lte/in/contains/empty/not_empty) | yes |  |  |
| `value` | object | no |  |  |

### ConnectorStatus

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `name` | string | yes |  |  |
| `campaign_id` | string (uuid) | yes |  |  |
| `campaign` | string | yes |  |  |
| `enabled` | boolean | yes |  |  |
| `target` | string or null | yes |  |  |
| `secret_set` | boolean | yes |  |  |
| `every_min` | integer | yes |  |  |
| `last_run_at` | string (date-time) or null | yes |  |  |
| `last_ok_at` | string (date-time) or null | yes |  |  |
| `last_status` | string or null | yes |  |  |
| `last_error` | string or null | yes |  |  |
| `last_stats` | object | yes |  |  |

### ConsentIn

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `notice_version` | string | yes | minLength=1, maxLength=20 |  |

### CoverageOut

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `level` | AreaLevel | yes |  |  |
| `areas` | array of AreaCoverage | yes |  |  |
| `supervision` | array of SupervisionCoverage | yes |  |  |

### DailyRow

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `date` | string (date) | yes |  |  |
| `active_collectors` | integer | yes |  |  |
| `submissions` | integer | yes |  |  |
| `distance_km` | number | yes |  |  |
| `flags` | integer | yes |  |  |
| `avg_risk` | number | yes |  |  |

### DayPlanIn

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `lat` | number | yes | minimum=-90.0, maximum=90.0 |  |
| `lon` | number | yes | minimum=-180.0, maximum=180.0 |  |
| `return_to_start` | boolean or null | no |  |  |
| `assignment_ids` | array of string (uuid) or null | no |  | Default: all open assignments |

### DayPlanOut

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `plan_id` | string (uuid) | yes |  |  |
| `source` | string | yes |  | vroom = optimised on roads; heuristic = straight-line estimate |
| `distance_m` | number | yes |  |  |
| `duration_s` | integer | yes |  |  |
| `stops` | array of PlanStopOut | yes |  |  |
| `geometry` | array of array of number | yes |  |  |

### DaySubmissionOut

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `id` | string (uuid) | yes |  |  |
| `started_at` | string (date-time) | yes |  |  |
| `ended_at` | string (date-time) | yes |  |  |
| `duration_s` | integer | yes |  |  |
| `visit_point_id` | string (uuid) or null | yes |  |  |
| `lat` | number or null | yes |  |  |
| `lon` | number or null | yes |  |  |

### DaySummaryOut

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `local_date` | string (date) | yes |  |  |
| `distance_m` | number | yes |  |  |
| `n_gps_points` | integer | yes |  |  |
| `n_mock_points` | integer | yes |  |  |
| `n_stops` | integer | yes |  |  |
| `n_stops_at_points` | integer | yes |  |  |
| `total_dwell_s` | integer | yes |  |  |
| `median_dwell_s` | integer | yes |  |  |
| `moving_s` | integer | yes |  |  |
| `stationary_s` | integer | yes |  |  |
| `n_gaps` | integer | yes |  |  |
| `gap_s` | integer | yes |  |  |
| `first_activity` | string (date-time) or null | yes |  |  |
| `last_activity` | string (date-time) or null | yes |  |  |
| `assigned` | integer | yes |  |  |
| `completed` | integer | yes |  |  |
| `n_submissions` | integer | yes |  |  |
| `computed_at` | string (date-time) | yes |  |  |

### DeviceEventIn

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `id` | string (uuid) | yes |  |  |
| `type` | string | yes | minLength=1, maxLength=40, pattern=^[a-z_]+$ |  |
| `occurred_at` | string (date-time) | yes |  |  |
| `shift_id` | string (uuid) or null | no |  |  |
| `details` | object | no | default={} |  |

### DeviceEventOut

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `type` | string | yes |  |  |
| `occurred_at` | string (date-time) | yes |  |  |
| `details` | object | yes |  |  |

### DeviceIn

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `id` | string (uuid) | yes |  |  |
| `model` | string or null | no | maxLength=120 |  |
| `android_version` | string or null | no | maxLength=20 |  |
| `app_version` | string or null | no | maxLength=20 |  |

### DeviceOut

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `id` | string (uuid) | yes |  |  |
| `user_id` | string (uuid) or null | yes |  |  |
| `user_name` | string or null | yes |  |  |
| `username` | string or null | yes |  |  |
| `model` | string or null | yes |  |  |
| `android_version` | string or null | yes |  |  |
| `app_version` | string or null | yes |  |  |
| `last_seen_at` | string (date-time) or null | yes |  |  |
| `push_enabled` | boolean | yes |  |  |
| `is_blocked` | boolean | yes |  |  |
| `blocked_at` | string (date-time) or null | yes |  |  |
| `block_reason` | string or null | yes |  |  |
| `wipe_requested` | boolean | yes |  |  |
| `wiped_at` | string (date-time) or null | yes |  |  |
| `app_errors_7d` | integer | no | default=0 |  |

### DeviceUsageOut

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `date_from` | string (date) | yes |  |  |
| `date_to` | string (date) | yes |  |  |
| `collectors` | array of DeviceUsageRow | yes |  |  |
| `overall_battery_8h` | number or null | yes |  |  |
| `overall_mb_per_day` | number or null | yes |  |  |
| `target_battery_8h` | number | no | default=25.0 |  |

### DeviceUsageRow

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `id` | string (uuid) | yes |  |  |
| `full_name` | string | yes |  |  |
| `team_name` | string | yes |  |  |
| `phone_models` | array of string | yes |  |  |
| `shifts` | integer | yes |  |  |
| `hours` | number | yes |  |  |
| `battery_per_hour` | number or null | yes |  | % per hour, shifts without charging |
| `battery_8h` | number or null | yes |  | projected % for an 8-hour shift |
| `mb_per_day` | number or null | yes |  |  |
| `gps_points_per_hour` | number or null | yes |  |  |

### FlagActionOut

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `id` | string (uuid) | yes |  |  |
| `action` | string | yes |  |  |
| `comment` | string or null | yes |  |  |
| `data` | object | yes |  |  |
| `actor_id` | string (uuid) or null | yes |  |  |
| `actor_name` | string or null | yes |  |  |
| `created_at` | string (date-time) | yes |  |  |

### FlagOut

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `id` | string (uuid) | yes |  |  |
| `rule_id` | string | yes |  |  |
| `title` | string | yes |  |  |
| `severity` | Severity | yes |  |  |
| `status` | FlagStatus | yes |  |  |
| `escalated` | boolean | yes |  |  |
| `collector_id` | string (uuid) | yes |  |  |
| `collector_name` | string | yes |  |  |
| `local_date` | string (date) | yes |  |  |
| `subject_type` | string | yes |  |  |
| `subject_id` | string | yes |  |  |
| `details` | object | yes |  |  |
| `resolution_comment` | string or null | yes |  |  |
| `created_at` | string (date-time) | yes |  |  |
| `updated_at` | string (date-time) | yes |  |  |
| `actions` | array of FlagActionOut or null | no |  |  |

### FlagPage

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `total` | integer | yes |  |  |
| `items` | array of FlagOut | yes |  |  |

### FlagReplyIn

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `id` | string (uuid) | yes |  |  |
| `flag_id` | string (uuid) | yes |  |  |
| `comment` | string | yes | minLength=1, maxLength=2000 |  |
| `sent_at` | string (date-time) | yes |  |  |

### FormCheckOut

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `ok` | boolean | yes |  |  |
| `error` | string or null | no |  |  |
| `id_string` | string or null | no |  |  |
| `version` | string or null | no |  |  |
| `title` | string or null | no |  |  |
| `exists` | boolean | no | default=False |  |
| `version_exists` | boolean | no | default=False |  |
| `schema` | object or null | no |  |  |

### FormItem

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `id` | string (uuid) | yes |  |  |
| `campaign_id` | string (uuid) | yes |  |  |
| `name` | string | yes |  |  |
| `kind` | string | yes |  |  |
| `is_active` | boolean | yes |  |  |
| `submissions` | integer | yes |  |  |
| `last_submission` | string (date-time) or null | yes |  |  |

### FormOut

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `form_id` | string (uuid) | yes |  |  |
| `campaign_id` | string (uuid) | yes |  |  |
| `id_string` | string | yes |  |  |
| `name` | string | yes |  |  |
| `kind` | string | yes |  |  |
| `is_active` | boolean | yes |  |  |
| `versions` | array of FormVersionOut | yes |  |  |

### FormUpdate

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `is_active` | boolean | yes |  |  |

### FormVersionOut

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `form_id` | string (uuid) | yes |  |  |
| `version_id` | string (uuid) | yes |  |  |
| `campaign_id` | string (uuid) | yes |  |  |
| `id_string` | string | yes |  |  |
| `name` | string | yes |  |  |
| `kind` | string | yes |  |  |
| `version` | string | yes |  |  |
| `published_at` | string (date-time) | yes |  |  |
| `schema` | object or null | no |  |  |

### GeoPointIn

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `lat` | number | yes | minimum=-90.0, maximum=90.0 |  |
| `lon` | number | yes | minimum=-180.0, maximum=180.0 |  |
| `accuracy_m` | number or null | no | minimum=0.0 |  |

### GpsPointIn

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `id` | string (uuid) | yes |  |  |
| `recorded_at` | string (date-time) | yes |  |  |
| `lat` | number | yes | minimum=-90.0, maximum=90.0 |  |
| `lon` | number | yes | minimum=-180.0, maximum=180.0 |  |
| `accuracy_m` | number or null | no | minimum=0.0 |  |
| `altitude_m` | number or null | no |  |  |
| `speed_mps` | number or null | no |  |  |
| `bearing` | number or null | no |  |  |
| `battery_pct` | integer or null | no | minimum=0.0, maximum=100.0 |  |
| `is_mock` | boolean | no | default=False |  |
| `provider` | string or null | no | maxLength=20 |  |
| `network_type` | string or null | no | maxLength=20 |  |
| `shift_id` | string (uuid) or null | no |  |  |

### HTTPValidationError

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `detail` | array of ValidationError | no |  |  |

### HeartbeatIn

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `device_id` | string (uuid) | yes |  |  |
| `recorded_at` | string (date-time) | yes |  |  |
| `lat` | number or null | no | minimum=-90.0, maximum=90.0 |  |
| `lon` | number or null | no | minimum=-180.0, maximum=180.0 |  |
| `accuracy_m` | number or null | no | minimum=0.0 |  |
| `battery_pct` | integer or null | no | minimum=0.0, maximum=100.0 |  |
| `shift_active` | boolean | no | default=False |  |
| `pending_count` | integer | no | minimum=0.0, default=0 |  |
| `app_version` | string or null | no | maxLength=20 |  |

### HeartbeatOut

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `server_time` | string (date-time) | yes |  |  |
| `heartbeat_every_s` | integer | yes |  |  |

### ImportOut

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `dry_run` | boolean | yes |  |  |
| `fields` | array of string | yes |  |  |
| `collector_field` | string or null | yes |  |  |
| `rows` | array of ImportRow | yes |  |  |
| `created` | integer | yes |  |  |
| `assigned` | AssignResult or null | no |  |  |

### ImportReport

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `created` | integer | no | default=0 |  |
| `updated` | integer | no | default=0 |  |
| `assignments_created` | integer | no | default=0 |  |
| `errors` | array of object | no | default=[] |  |

### ImportRow

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `row` | integer | yes |  |  |
| `name` | string | yes |  |  |
| `collector` | string or null | yes |  |  |
| `collector_id` | string (uuid) or null | yes |  |  |
| `points_inside` | integer | yes |  |  |
| `error` | string or null | no |  |  |
| `geometry` | object or null | no |  |  |

### KpiIn

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `form_id` | string (uuid) | yes |  |  |
| `name` | string | yes | minLength=1, maxLength=200 |  |
| `description` | string or null | no | maxLength=1000 |  |
| `agg` | string (count/sum/avg/min/max/median/distinct/percent) | yes |  |  |
| `field` | string or null | no | maxLength=200 |  |
| `filters` | array of Condition | no | default=[] |  |
| `numerator` | array of Condition | no | default=[] |  |
| `target` | number or null | no |  |  |
| `higher_is_better` | boolean | no | default=True |  |
| `unit` | string or null | no | maxLength=20 |  |
| `breakdown` | string (team/collector/day/area) | no | default=team |  |
| `position` | integer | no | default=0 |  |

### KpiOut

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `form_id` | string (uuid) | yes |  |  |
| `name` | string | yes | minLength=1, maxLength=200 |  |
| `description` | string or null | no | maxLength=1000 |  |
| `agg` | string (count/sum/avg/min/max/median/distinct/percent) | yes |  |  |
| `field` | string or null | no | maxLength=200 |  |
| `filters` | array of Condition | no | default=[] |  |
| `numerator` | array of Condition | no | default=[] |  |
| `target` | number or null | no |  |  |
| `higher_is_better` | boolean | no | default=True |  |
| `unit` | string or null | no | maxLength=20 |  |
| `breakdown` | string (team/collector/day/area) | no | default=team |  |
| `position` | integer | no | default=0 |  |
| `id` | string (uuid) | yes |  |  |
| `campaign_id` | string (uuid) | yes |  |  |
| `form_name` | string | yes |  |  |

### LiveCollector

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `id` | string (uuid) | yes |  |  |
| `username` | string | yes |  |  |
| `full_name` | string | yes |  |  |
| `phone` | string or null | yes |  |  |
| `team_id` | string (uuid) | yes |  |  |
| `team_name` | string | yes |  |  |
| `status` | string (moving/at_point/idle/off_shift/offline/never_seen) | yes |  |  |
| `last_seen_at` | string (date-time) or null | yes |  | Newest heartbeat or GPS fix |
| `lat` | number or null | yes |  |  |
| `lon` | number or null | yes |  |  |
| `accuracy_m` | number or null | yes |  |  |
| `battery_pct` | integer or null | yes |  |  |
| `on_shift` | boolean | yes |  |  |
| `shift_started_at` | string (date-time) or null | yes |  |  |
| `pending_sync` | integer | yes |  | Records on the phone not yet synced (last heartbeat) |
| `at_point_name` | string or null | no |  |  |
| `assigned_today` | integer | yes |  |  |
| `done_today` | integer | yes |  |  |
| `open_flags` | integer | yes |  |  |
| `open_high_flags` | integer | yes |  |  |
| `risk_score` | integer | yes |  |  |
| `distance_m` | number | yes |  |  |

### LoginIn

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `username` | string | yes | minLength=1, maxLength=80 |  |
| `password` | string | yes | minLength=1, maxLength=200 |  |
| `device_id` | string (uuid) or null | no |  |  |

### MediaOut

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `submission_id` | string (uuid) | yes |  |  |
| `field_name` | string | yes |  |  |
| `size_bytes` | integer | yes |  |  |

### MessageIn

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `body` | string | yes | minLength=1, maxLength=2000 |  |
| `recipient_id` | string (uuid) or null | no |  |  |
| `team_id` | string (uuid) or null | no |  | Send to the whole team (broadcast) |

### MessageOut

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `id` | string (uuid) | yes |  |  |
| `sender_id` | string (uuid) | yes |  |  |
| `sender_name` | string | yes |  |  |
| `recipient_id` | string (uuid) or null | yes |  |  |
| `team_id` | string (uuid) or null | yes |  |  |
| `flag_id` | string (uuid) or null | yes |  |  |
| `body` | string | yes |  |  |
| `sent_at` | string (date-time) | yes |  |  |
| `read_at` | string (date-time) or null | yes |  |  |

### OverviewRow

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `visit_point_id` | string (uuid) | yes |  |  |
| `collector_id` | string (uuid) | yes |  |  |
| `status` | string | yes |  |  |
| `planned_date` | string (date) or null | yes |  |  |

### PasswordReset

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `new_password` | string | yes | minLength=8, maxLength=200 |  |

### PhoneMessageIn

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `id` | string (uuid) | yes |  |  |
| `recipient_id` | string (uuid) | yes |  |  |
| `body` | string | yes | minLength=1, maxLength=2000 |  |
| `sent_at` | string (date-time) | yes |  |  |

### PlanStopOut

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `order` | integer | yes |  |  |
| `assignment_id` | string (uuid) | yes |  |  |
| `visit_point_id` | string (uuid) | yes |  |  |
| `name` | string | yes |  |  |
| `lat` | number | yes |  |  |
| `lon` | number | yes |  |  |
| `arrival_offset_s` | integer | yes |  |  |
| `leg_distance_m` | number | yes |  |  |
| `leg_duration_s` | integer | yes |  |  |
| `scheduled` | boolean | yes |  |  |

### PlannedRouteOut

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `created_at` | string (date-time) | yes |  |  |
| `source` | string | yes |  |  |
| `distance_m` | number | yes |  |  |
| `duration_s` | integer | yes |  |  |
| `stop_order` | array of string | yes |  | assignment ids in the suggested order |
| `geometry` | array of array of number | yes |  | [lon, lat] |

### PointIn

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `campaign_id` | string (uuid) | yes |  |  |
| `name` | string | yes | minLength=1, maxLength=200 |  |
| `external_id` | string or null | no | maxLength=100 |  |
| `type` | PointType | no | default=household |  |
| `lat` | number | yes | minimum=-90.0, maximum=90.0 |  |
| `lon` | number | yes | minimum=-180.0, maximum=180.0 |  |
| `geofence_m` | integer or null | no | minimum=5.0, maximum=5000.0 |  |
| `priority` | integer | no | minimum=0.0, maximum=100.0, default=0 |  |
| `collector_id` | string (uuid) or null | no |  |  |
| `planned_date` | string (date) or null | no |  |  |

### PointPatch

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `name` | string or null | no | minLength=1, maxLength=200 |  |
| `type` | PointType or null | no |  |  |
| `lat` | number or null | no | minimum=-90.0, maximum=90.0 |  |
| `lon` | number or null | no | minimum=-180.0, maximum=180.0 |  |
| `geofence_m` | integer or null | no | minimum=5.0, maximum=5000.0 |  |
| `priority` | integer or null | no | minimum=0.0, maximum=100.0 |  |

### PointsDeleteIn

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `visit_point_ids` | array of string (uuid) | yes | maxItems=5000, minItems=1 |  |

### PointsDeleteOut

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `removed` | integer | yes |  |  |
| `skipped` | array of object | yes |  |  |

### PreviewRow

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `area_code` | string | yes |  |  |
| `area` | string | yes |  |  |
| `org_unit` | string or null | yes |  |  |
| `values` | object | yes |  |  |

### PrivacyOut

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `notice` | object | yes |  |  |
| `accepted_version` | string or null | yes |  |  |
| `accepted_at` | string (date-time) or null | yes |  |  |
| `needs_acceptance` | boolean | yes |  |  |

### PushTokenIn

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `device_id` | string (uuid) | yes |  |  |
| `token` | string or null | no | maxLength=300 | null to unregister |

### ReassignIn

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `assignment_ids` | array of string (uuid) | yes | maxItems=500, minItems=1 |  |
| `to_collector_id` | string (uuid) | yes |  |  |
| `reason` | string or null | no | maxLength=500 |  |

### ReassignOut

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `moved` | array of string (uuid) | yes |  |  |
| `skipped` | array of object | yes |  |  |

### RefreshIn

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `refresh_token` | string | yes | minLength=20 |  |

### RejectedItem

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `kind` | string | yes |  |  |
| `id` | string (uuid) | yes |  |  |
| `error` | string | yes |  |  |

### RelayIn

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `id` | string (uuid) | yes |  |  |
| `collector_id` | string (uuid) | yes |  |  |
| `nonce` | string | yes | minLength=16, maxLength=24 |  |
| `ciphertext` | string | yes | minLength=24, maxLength=1500000 |  |
| `scanned_at` | string (date-time) | yes |  | Supervisor's phone time when it was received |

### RelayKeyOut

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `user_id` | string (uuid) | yes |  |  |
| `key` | string | yes |  | base64 of 32 bytes; keep in the phone's secure storage |

### RiskRow

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `collector_id` | string (uuid) | yes |  |  |
| `collector_name` | string | yes |  |  |
| `username` | string | yes |  |  |
| `local_date` | string (date) | yes |  |  |
| `risk_score` | integer | yes |  |  |
| `risk_breakdown` | object | yes |  |  |
| `open_flags` | integer | yes |  |  |
| `completed` | integer | yes |  |  |
| `n_submissions` | integer | yes |  |  |
| `n_stops_at_points` | integer | yes |  |  |
| `distance_m` | number | yes |  |  |

### RouteOut

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `source` | string | yes |  | osrm = road route; straight_line = estimate (routing offline) |
| `distance_m` | number | yes |  |  |
| `duration_s` | integer | yes |  |  |
| `geometry` | array of array of number | yes |  |  |
| `steps` | array of object | yes |  |  |

### ShiftIn

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `id` | string (uuid) | yes |  |  |
| `started_at` | string (date-time) | yes |  |  |
| `ended_at` | string (date-time) or null | no |  |  |
| `end_reason` | string or null | no | maxLength=30 |  |
| `start_location` | GeoPointIn or null | no |  |  |
| `end_location` | GeoPointIn or null | no |  |  |

### StatusIn

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `device_id` | string (uuid) | yes |  |  |
| `wiped` | boolean | no | default=False | the phone reports it has erased itself |

### StatusOut

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `blocked` | boolean | yes |  |  |
| `wipe` | boolean | yes |  |  |

### StopOut

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `id` | string (uuid) | yes |  |  |
| `started_at` | string (date-time) | yes |  |  |
| `ended_at` | string (date-time) | yes |  |  |
| `dwell_s` | integer | yes |  |  |
| `lat` | number | yes |  |  |
| `lon` | number | yes |  |  |
| `n_points` | integer | yes |  |  |
| `classification` | string | yes |  |  |
| `visit_point_id` | string (uuid) or null | yes |  |  |
| `visit_point_name` | string or null | yes |  |  |
| `distance_to_point_m` | number or null | yes |  |  |
| `submission_ids` | array of string | yes |  |  |

### SubmissionIn

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `id` | string (uuid) | yes |  |  |
| `form_version_id` | string (uuid) | yes |  |  |
| `shift_id` | string (uuid) or null | no |  |  |
| `assignment_id` | string (uuid) or null | no |  |  |
| `visit_point_id` | string (uuid) or null | no |  |  |
| `started_at` | string (date-time) | yes |  |  |
| `ended_at` | string (date-time) | yes |  |  |
| `start_location` | GeoPointIn or null | no |  |  |
| `end_location` | GeoPointIn or null | no |  |  |
| `data` | object | yes |  |  |

### SupervisionCoverage

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `team_id` | string (uuid) | yes |  |  |
| `team_name` | string | yes |  |  |
| `collectors` | integer | yes |  |  |
| `spot_checked` | integer | yes |  | collectors with at least one spot check in the period |
| `never_checked` | array of string | yes |  |  |

### SyncContactOut

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `id` | string (uuid) | yes |  |  |
| `full_name` | string | yes |  |  |
| `phone` | string or null | yes |  |  |

### SyncFlagOut

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `id` | string (uuid) | yes |  |  |
| `title` | string | yes |  |  |
| `local_date` | string (date) | yes |  |  |
| `status` | string | yes |  |  |
| `details` | object | yes |  |  |

### SyncMessageOut

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `id` | string (uuid) | yes |  |  |
| `sender_id` | string (uuid) | yes |  |  |
| `sender_name` | string | yes |  |  |
| `recipient_id` | string (uuid) or null | yes |  |  |
| `flag_id` | string (uuid) or null | yes |  |  |
| `body` | string | yes |  |  |
| `sent_at` | string (date-time) | yes |  |  |

### SyncPullOut

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `server_time` | string (date-time) | yes |  |  |
| `user` | UserOut | yes |  |  |
| `campaigns` | array of CampaignSyncOut | yes |  |  |
| `forms` | array of FormVersionOut | yes |  |  |
| `assignments` | array of AssignmentOut | yes |  |  |
| `messages` | array of SyncMessageOut | no | default=[] |  |
| `my_flags` | array of SyncFlagOut | no | default=[] |  |
| `supervisors` | array of SyncContactOut | no | default=[] |  |
| `team_members` | array of TeamMemberSyncOut | no | default=[] | Collectors this user supervises (supervisors only) |
| `work_areas` | array of SyncWorkAreaOut | no | default=[] | Own work areas; supervisors also get their collectors' |

### SyncPushIn

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `device` | DeviceIn | yes |  |  |
| `device_time` | string (date-time) | yes |  |  |
| `shifts` | array of ShiftIn | no | default=[] |  |
| `submissions` | array of SubmissionIn | no | default=[] |  |
| `assignment_updates` | array of AssignmentUpdateIn | no | default=[] |  |
| `gps_points` | array of GpsPointIn | no | default=[] |  |
| `device_events` | array of DeviceEventIn | no | default=[] |  |
| `messages` | array of PhoneMessageIn | no | default=[] |  |
| `flag_replies` | array of FlagReplyIn | no | default=[] |  |
| `relays` | array of RelayIn | no | maxItems=20, default=[] |  |

### SyncPushOut

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `server_time` | string (date-time) | yes |  |  |
| `accepted` | object | yes |  |  |
| `rejected` | array of RejectedItem | yes |  |  |

### SyncWorkAreaOut

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `id` | string (uuid) | yes |  |  |
| `collector_id` | string (uuid) | yes |  |  |
| `name` | string | yes |  |  |
| `geometry` | object | yes |  |  |
| `valid_from` | string (date) or null | yes |  |  |
| `valid_to` | string (date) or null | yes |  |  |

### TeamAssignmentOut

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `id` | string (uuid) | yes |  |  |
| `collector_id` | string (uuid) | yes |  |  |
| `status` | AssignmentStatus | yes |  |  |
| `kind` | string | yes |  |  |
| `planned_date` | string (date) or null | yes |  |  |
| `visit_point` | VisitPointOut | yes |  |  |

### TeamCreate

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `campaign_id` | string (uuid) | yes |  |  |
| `name` | string | yes | minLength=1, maxLength=200 |  |
| `admin_area_id` | string (uuid) | yes |  |  |

### TeamLiveOut

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `server_time` | string (date-time) | yes |  |  |
| `local_date` | string (date) | yes |  |  |
| `teams` | array of object | yes |  |  |
| `collectors` | array of LiveCollector | yes |  |  |

### TeamMemberIn

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `user_id` | string (uuid) | yes |  |  |
| `role_in_team` | TeamRole | yes |  |  |

### TeamMemberOut

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `id` | string (uuid) | yes |  |  |
| `user_id` | string (uuid) | yes |  |  |
| `role_in_team` | TeamRole | yes |  |  |
| `active_from` | string (date) | yes |  |  |
| `active_to` | string (date) or null | yes |  |  |

### TeamMemberSyncOut

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `id` | string (uuid) | yes |  |  |
| `username` | string | yes |  |  |
| `full_name` | string | yes |  |  |
| `phone` | string or null | yes |  |  |
| `team_id` | string (uuid) | yes |  |  |
| `team_name` | string | yes |  |  |

### TeamOut

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `id` | string (uuid) | yes |  |  |
| `campaign_id` | string (uuid) | yes |  |  |
| `name` | string | yes |  |  |
| `admin_area_id` | string (uuid) | yes |  |  |
| `members` | array of TeamMemberOut | no | default=[] |  |

### TeamOverviewOut

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `date_from` | string (date) | yes |  |  |
| `date_to` | string (date) | yes |  |  |
| `collectors` | array of CollectorStats | yes |  |  |
| `daily` | array of DailyRow | yes |  |  |

### TeamUpdate

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `name` | string or null | no | minLength=1, maxLength=200 |  |
| `admin_area_id` | string (uuid) or null | no |  |  |

### TokenCreated

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `id` | string (uuid) | yes |  |  |
| `name` | string | yes |  |  |
| `prefix` | string | yes |  |  |
| `created_at` | string (date-time) | yes |  |  |
| `expires_at` | string (date-time) or null | yes |  |  |
| `last_used_at` | string (date-time) or null | yes |  |  |
| `token` | string | yes |  |  |

### TokenIn

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `name` | string | yes | minLength=1, maxLength=100 |  |
| `expires_days` | integer or null | no | default=365, minimum=1.0, maximum=3650.0 |  |

### UnassignIn

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `visit_point_ids` | array of string (uuid) | yes | maxItems=5000, minItems=1 |  |
| `collector_id` | string (uuid) or null | no |  |  |

### UnassignOut

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `removed` | integer | yes |  |  |
| `skipped` | array of object | yes |  |  |

### UserCreate

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `username` | string | yes | minLength=3, maxLength=80, pattern=^[A-Za-z0-9_.\-]+$ |  |
| `full_name` | string | yes | minLength=1, maxLength=200 |  |
| `password` | string | yes | minLength=8, maxLength=200 |  |
| `role` | Role | yes |  |  |
| `phone` | string or null | no | maxLength=32 |  |
| `email` | string (email) or null | no |  |  |
| `language` | string | no | default=en |  |
| `area_ids` | array of string (uuid) | no | default=[] |  |
| `team_id` | string (uuid) or null | no |  |  |

### UserOut

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `id` | string (uuid) | yes |  |  |
| `username` | string | yes |  |  |
| `full_name` | string | yes |  |  |
| `phone` | string or null | yes |  |  |
| `email` | string or null | yes |  |  |
| `role` | Role | yes |  |  |
| `status` | UserStatus | yes |  |  |
| `language` | string | yes |  |  |
| `last_login_at` | string (date-time) or null | yes |  |  |
| `area_ids` | array of string (uuid) | no | default=[] |  |
| `team_ids` | array of string (uuid) | no | default=[] |  |

### UserUpdate

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `full_name` | string or null | no | maxLength=200 |  |
| `phone` | string or null | no | maxLength=32 |  |
| `email` | string (email) or null | no |  |  |
| `status` | UserStatus or null | no |  |  |
| `language` | string or null | no |  |  |
| `area_ids` | array of string (uuid) or null | no |  |  |

### ValidationError

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `loc` | array of string or integer | yes |  |  |
| `msg` | string | yes |  |  |
| `type` | string | yes |  |  |
| `input` | object | no |  |  |
| `ctx` | object | no |  |  |

### VisitPointOut

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `id` | string (uuid) | yes |  |  |
| `campaign_id` | string (uuid) | yes |  |  |
| `external_id` | string | yes |  |  |
| `name` | string | yes |  |  |
| `type` | PointType | yes |  |  |
| `admin_area_id` | string (uuid) or null | yes |  |  |
| `lat` | number | yes |  |  |
| `lon` | number | yes |  |  |
| `geofence_m` | integer | yes |  |  |
| `priority` | integer | yes |  |  |
| `window_start` | string (time) or null | yes |  |  |
| `window_end` | string (time) or null | yes |  |  |
| `attributes` | object | yes |  |  |

### VisitPointPage

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `total` | integer | yes |  |  |
| `items` | array of VisitPointOut | yes |  |  |

### WorkAreaIn

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `collector_id` | string (uuid) | yes |  |  |
| `campaign_id` | string (uuid) or null | no |  |  |
| `name` | string | yes | minLength=1, maxLength=200 |  |
| `geometry` | object | yes |  | GeoJSON Polygon or MultiPolygon (lon/lat) |
| `valid_from` | string (date) or null | no |  |  |
| `valid_to` | string (date) or null | no |  |  |
| `source` | string | no | pattern=^(drawn|phone)$, default=drawn |  |
| `replace_existing` | boolean | no | default=False | Switch off this collector's other areas |
| `assign_points` | boolean | no | default=False | Give the collector every point inside |
| `move_from_others` | boolean | no | default=False |  |
| `planned_date` | string (date) or null | no |  |  |

### WorkAreaOut

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `id` | string (uuid) | yes |  |  |
| `campaign_id` | string (uuid) | yes |  |  |
| `collector_id` | string (uuid) | yes |  |  |
| `collector_name` | string | yes |  |  |
| `name` | string | yes |  |  |
| `geometry` | object | yes |  |  |
| `valid_from` | string (date) or null | yes |  |  |
| `valid_to` | string (date) or null | yes |  |  |
| `is_active` | boolean | yes |  |  |
| `source` | string | yes |  |  |
| `points_inside` | integer | yes |  |  |

### WorkAreaPatch

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `name` | string or null | no | minLength=1, maxLength=200 |  |
| `geometry` | object or null | no |  |  |
| `valid_from` | string (date) or null | no |  |  |
| `valid_to` | string (date) or null | no |  |  |
| `is_active` | boolean or null | no |  |  |

### WorkAreaSaved

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `area` | WorkAreaOut | yes |  |  |
| `assigned` | AssignResult or null | no |  |  |

### app__api__v1__form_data__TokenOut

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `id` | string (uuid) | yes |  |  |
| `name` | string | yes |  |  |
| `prefix` | string | yes |  |  |
| `created_at` | string (date-time) | yes |  |  |
| `expires_at` | string (date-time) or null | yes |  |  |
| `last_used_at` | string (date-time) or null | yes |  |  |

### app__schemas__TokenOut

| Field | Type | Required | Rules | Description |
|---|---|---|---|---|
| `access_token` | string | yes |  |  |
| `refresh_token` | string | yes |  |  |
| `token_type` | string | no | default=bearer |  |
| `expires_in` | integer | yes |  |  |
| `user` | UserOut | yes |  |  |

