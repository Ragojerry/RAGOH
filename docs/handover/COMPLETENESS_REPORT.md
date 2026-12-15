# Documentation completeness report

Prepared 15 December 2026, code at commit `b0e7ce4`. **Status:** Complete = everything the brief asks for is covered from evidence; Partial = covered, but some items need the owner to confirm live state or were not possible here; Not done = deliberately left for the owner.

| Documentation area | Status | Evidence | Outstanding gaps |
|---|---|---|---|
| 01 System overview and architecture | Complete | Code, Terraform, compose, workflows; 5 diagrams | Live AWS state not inspected [C] |
| 02 Component inventory | Complete | `reference/components.csv` (180 rows), `dependencies.csv` (162) generated from the code | — |
| 03 User guide | Complete | 37 web screenshots (demo data); 21 phone screens described from the code, no images (owner's choice) | Phone screens not shown running on a device; replay anomalies K1/K2 to confirm in a normal browser |
| 04 Roles, permissions, workflows | Complete | `require_roles` in every router; `services/scope.py`; permission matrix checked against the API inventory | The brief's "data reviewer" role does not exist (stated, not invented) |
| 05 Spatial and GIS | Complete | PostGIS columns, geofence/work-area code, routing services; spatial checks listed | Boundary data accuracy (official FCT wards) not verified; routing data on staging [C] |
| 06 API | Complete | `reference/openapi.yaml`, 108 operations in `api_inventory.csv`, `api_reference.md`; examples captured from the running API; 23 API screenshots | — |
| 07 Database | Complete | 35 tables / 351 columns from a database migrated to head; `schema.sql`; ERD; sample queries run on demo data | Live row counts/size not taken (staging not accessed) [C] |
| 08 Infrastructure and provisioning | Partial | Terraform, CloudFormation, deploy scripts, cron | Live resources, instance id, budget alarm, IAM state to confirm with the read-only commands in §6 [C] |
| 09 Installation and deployment | Complete | Local install, migrations, seed and tests actually run; CI/CD steps from the workflows | Fresh-account provisioning not rehearsed (would change AWS) |
| 10 Security | Partial | Desk review: 20 findings S1–S20, none Critical | No penetration test or live configuration review; APK keystore and MFA status [C] |
| 11 Integrations and dependencies | Partial | Connector code, settings, external services listed | Whether Sentry, Firebase/Expo push, ES/DHIS2/DIGIT are configured on staging [C] |
| 12 Testing and QA | Complete | 234 tests run and passing; backend coverage 88%; known issues K1–K16; regression checklist | No UAT records; no device/field test (per PROGRESS) |
| 13 Troubleshooting and maintenance | Complete | Error messages and codes taken from the code; log locations from compose/cron | — |
| 14 Backup and disaster recovery | Partial | Backup cron, S3 lifecycle, restore procedure; scripts in `database/` | Restore never tested on the server; photos not backed up (S1); RTO/RPO are recommendations, not agreed |
| 15 Closure and archival | Complete (plan) | Options A–D, checklist (19 steps), cost estimate (AWS list prices, eu-north-1, **estimates**) | **Awaiting owner approval** — nothing has been shut down, deleted or changed |
| 16 Reconstruction and roadmap | Complete | Restart steps, conventions, debt, outstanding features, proposals kept separate | — |
| 17 Traceability matrix | Complete | 34 functions traced screen → component → API → service → tables → output | — |
| Archive build | Not done (by request) | `ARCHIVE_BUILD_PLAN.md`; pandoc → DOCX, LibreOffice → PDF and CSV → XLSX tried on samples | Owner will build the archive, take the database/photo dumps and export secrets |
| Configuration templates | Complete | `config-templates/` (no values) | Real values held in SSM / GitHub / by the owner |

## Items the owner needs to confirm or decide
1. **Closure option** (Document 15 recommends Option C) — explicit approval needed before any action.
2. APK release keystore: were `ANDROID_KEYSTORE_*` secrets set, and where is the original file kept?
3. Firebase project / `GOOGLE_SERVICES_JSON_B64` and `EXPO_PROJECT_ID` — set up?
4. Routing data (OSRM / offline map) present on staging?
5. Sentry DSN and the AWS budget alarm — configured?
6. Whether any staging photos need keeping (they are not in the nightly backup).

## Secrets check
`docs/handover/` and `tools/handover/` were scanned on 15 Dec 2026 for AWS keys, private keys, JWTs, API tokens (`rgh_…`), GitHub/Slack tokens and password assignments: **no matches**. Password fields were hidden in screenshots before capture; one suggested password in W28 was blurred.
