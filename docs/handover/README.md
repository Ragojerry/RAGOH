# RAGOH — technical handover documentation

Prepared 15 December 2026 from the code at commit `b0e7ce4` (after PR #24), running locally with demo data. This package documents the system **as built**. It does not change the application or the AWS infrastructure: no shutdown, deletion or change has been made. The closure plan (Document 15) waits for the owner's approval.

**Evidence labels:** **[V]** verified in code or by running it · **[I]** inferred from code, not observed running · **[C]** needs confirmation by the owner (live AWS state, accounts outside the repository, etc.). Costs are **estimates** from AWS list prices for eu-north-1. No passwords, keys or tokens appear in this folder; secrets are named, never shown.

## Documents
| # | Document | For |
|---|---|---|
| 01 | [System overview and architecture](01-system-overview-and-architecture.md) | Everyone |
| 02 | [Component inventory](02-component-inventory.md) | Developers |
| 03 | [User guide, screen by screen](03-user-guide.md) — web with screenshots, phone from the code | Users, trainers |
| 04 | [Roles, permissions and workflows](04-roles-permissions-and-workflows.md) | Managers, admins |
| 05 | [Spatial data and GIS](05-spatial-and-gis.md) | GIS, developers |
| 06 | [API documentation](06-api.md) + [full reference](reference/api_reference.md) | Developers, integrators |
| 07 | [Database and data dictionary](07-database.md) + [dictionary](reference/data_dictionary.md), [ERD](reference/erd.md) | Developers, data |
| 08 | [Infrastructure and provisioning](08-infrastructure-and-provisioning.md) | DevOps |
| 09 | [Installation and deployment](09-installation-and-deployment.md) | DevOps, developers |
| 10 | [Security assessment](10-security-assessment.md) | Owner, security |
| 11 | [Integrations and dependencies](11-integrations-and-dependencies.md) | Developers |
| 12 | [Testing and QA](12-testing-and-qa.md) | QA, developers |
| 13 | [Troubleshooting and maintenance](13-troubleshooting-and-maintenance.md) | Support |
| 14 | [Backup and disaster recovery](14-backup-and-disaster-recovery.md) | DevOps |
| 15 | [Closure and archival plan](15-closure-and-archival.md) — **awaiting approval** | Owner |
| 16 | [Reconstruction and roadmap](16-reconstruction-and-roadmap.md) | Next team |
| 17 | [Traceability matrix](17-traceability-matrix.md) | Developers, auditors |
| — | [Archive build plan](ARCHIVE_BUILD_PLAN.md) — how to produce the PDF/DOCX/XLSX archive | Owner |
| — | [Completeness report](COMPLETENESS_REPORT.md) | Owner |

## Other folders
| Folder | Contents |
|---|---|
| `reference/` | Generated inventories (CSV), OpenAPI spec, API reference, data dictionary, schema SQL, ERD, cost estimate, closure checklist |
| `screenshots/` | `web/W01–W37`, `api/A01–A21, A90–A91`, `captions.csv` (demo data only) |
| `database/` | `backup.sh`, `restore.sh`, `export_csv.sh` (not yet run on the server), `sample_queries.sql` (tested on demo data) |
| `config-templates/` | Sanitised `.env` templates, list of SSM parameters and GitHub variables/secrets |

## Regenerating the reference files
The CSV/Markdown files in `reference/` are produced by `tools/handover/generate.py` from the code and a database. Re-run it after code changes:
```bash
# a database migrated to head (schema) and, optionally, one with demo data (examples)
cd backend && uv sync && cd ..
RAGOH_DATABASE_URL=postgresql+psycopg://ragoh:ragoh@localhost:5432/ragoh_schema \
RAGOH_HANDOVER_SAMPLE_DB=postgresql+psycopg://ragoh:ragoh@localhost:5432/ragoh_demo \
backend/.venv/bin/python tools/handover/generate.py
pg_dump --schema-only --no-owner postgresql://ragoh:ragoh@localhost:5432/ragoh_schema > docs/handover/reference/schema.sql
```
Column descriptions live in `tools/handover/column_descriptions.yaml` (add new columns there). Screenshots: `tools/handover/screenshots.py` (Playwright; needs the API on :8000 and the web app on :5173 with demo data).
