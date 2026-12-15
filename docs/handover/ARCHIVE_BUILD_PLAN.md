# How to build the RAGOH archive (plan — to be carried out by the owner)

The documentation in `docs/handover/` is the **source** of the archive. This plan says how to turn it, the code and the data into the `RAGOH_SYSTEM_DOCUMENTATION_ARCHIVE/` folder requested in the handover brief. Nothing here has been run against the live system. The document conversions (pandoc → DOCX, LibreOffice → PDF, CSV → XLSX) were tried on one document and two CSVs on 15 Dec 2026 and work.

## 1. Tools needed (any computer)
- `git`, Python 3 with `openpyxl` (`pip install openpyxl`), **pandoc** 3.x, **LibreOffice** (for DOCX → PDF), Node 22 with `@mermaid-js/mermaid-cli` (`npx -p @mermaid-js/mermaid-cli mmdc …`) to turn the Mermaid diagrams into images, `zip`/`tar`, `sha256sum`, `gpg` (for secrets).
- AWS CloudShell access for the data/secrets parts.

## 2. Target structure and where each item comes from

| Archive folder / file | Source in the repository or system | How |
|---|---|---|
| `00_EXECUTIVE_SUMMARY/RAGOH_System_Overview.pdf` | `README.md` (this folder) + `01-system-overview-and-architecture.md` | §3 conversion |
| `00_EXECUTIVE_SUMMARY/RAGOH_Technical_Inventory.xlsx` | `reference/components.csv`, `api_inventory.csv`, `dependencies.csv`, `configuration.csv`, `database_objects.csv` (one sheet each) | §4 |
| `01_SYSTEM_ARCHITECTURE/System_Architecture.pdf` (+ .docx) | `01-…`, `02-component-inventory.md`, `17-traceability-matrix.md` | §3 |
| `01_SYSTEM_ARCHITECTURE/Architecture_Diagrams/` | Mermaid blocks in `01-…`, `04-…`, `07-…`, `08-…`, `14-…` | §3.1 renders them to SVG/PNG |
| `01_SYSTEM_ARCHITECTURE/Component_Inventory.xlsx` | `reference/components.csv` | §4 |
| `02_USER_GUIDES/RAGOH_User_Manual.pdf` (+ .docx) | `03-user-guide.md` | §3 |
| `02_USER_GUIDES/Administrator_Manual.pdf` | `03-user-guide.md` (A13–A19) + `08`, `13` | §3 (concatenate) |
| `02_USER_GUIDES/Role_Based_Workflows.pdf` | `04-roles-permissions-and-workflows.md` | §3 |
| `02_USER_GUIDES/Screenshots/` | `screenshots/web/` + `screenshots/captions.csv` | copy |
| `03_API_DOCUMENTATION/API_Technical_Documentation.pdf` | `06-api.md` + `reference/api_reference.md` | §3 |
| `03_API_DOCUMENTATION/OpenAPI_Specification.yaml` | `reference/openapi.yaml` | copy |
| `03_API_DOCUMENTATION/API_Inventory.xlsx` | `reference/api_inventory.csv` | §4 |
| `03_API_DOCUMENTATION/API_Screenshots/` | `screenshots/api/` | copy |
| `04_DATABASE_DOCUMENTATION/Database_Documentation.pdf` | `07-database.md` + `reference/data_dictionary.md` | §3 |
| `04_DATABASE_DOCUMENTATION/Data_Dictionary.xlsx` | `reference/data_dictionary.csv` (+ `database_objects.csv`) | §4 |
| `04_DATABASE_DOCUMENTATION/ERD/` | `reference/erd.md` (Mermaid) and the relationship diagram in `07-…` | §3.1 |
| `04_DATABASE_DOCUMENTATION/Database_Scripts/` | `database/*.sh`, `database/sample_queries.sql`, `reference/schema.sql` | copy |
| `05_INFRASTRUCTURE_AND_DEPLOYMENT/Server_Provisioning_Manual.pdf` | `08-infrastructure-and-provisioning.md` | §3 |
| `05_…/Installation_Guide.pdf` and `Deployment_Guide.pdf` | `09-installation-and-deployment.md` (split at §4 if two files are wanted) | §3 |
| `05_…/Configuration_Inventory.xlsx` | `reference/configuration.csv`, `campaign_config_defaults.csv` | §4 |
| `06_SECURITY_AND_INTEGRATIONS/Security_Assessment.pdf` | `10-security-assessment.md` | §3 |
| `06_…/Integration_Documentation.pdf` | `11-integrations-and-dependencies.md` + `docs/INTEGRATIONS.md` | §3 |
| `07_TESTING_AND_MAINTENANCE/Testing_Manual.pdf` | `12-testing-and-qa.md` | §3 |
| `07_…/Troubleshooting_Manual.pdf` | `13-troubleshooting-and-maintenance.md` | §3 |
| `08_BACKUP_AND_RECOVERY/Backup_Manual.pdf`, `Disaster_Recovery_Manual.pdf` | `14-backup-and-disaster-recovery.md` (§2 / §3–6) | §3 |
| `09_SYSTEM_CLOSURE/System_Closure_Checklist.xlsx` | `reference/system_closure_checklist.csv` | §4 |
| `09_…/Infrastructure_Cost_Inventory.xlsx` | `reference/infrastructure_cost_inventory.csv` (replace estimates with the real bill) | §4 |
| `10_FUTURE_RECONSTRUCTION/RAGOH_Reconstruction_Guide.pdf`, `Future_Development_Roadmap.pdf` | `16-reconstruction-and-roadmap.md` (§1–2 / §3–5) | §3 |
| `SOURCE_CODE_ARCHIVE/` | GitHub repository | §5 |
| `DATABASE_ARCHIVE/` | live server / S3 backups | §6 |
| `CONFIGURATION_ARCHIVE/` | `config-templates/`, `deploy/`, `infra/` (sanitised — no values) | copy |
| `MASTER_DOCUMENTATION/RAGOH_COMPLETE_SYSTEM_DOCUMENTATION.pdf` | `README.md` + documents 01–17 in order + `COMPLETENESS_REPORT.md` | §3.2 |

## 3. Converting the Markdown documents
Run from `docs/handover/`.

### 3.1 Render the diagrams first
Mermaid diagrams are text in the Markdown. mermaid-cli renders every ```mermaid block of a Markdown file to an image and writes a copy of the file that points to the images:
```bash
mkdir -p build/diagrams
for f in 0*.md 1*.md reference/erd.md; do
  npx -p @mermaid-js/mermaid-cli mmdc -i "$f" -o "build/$(basename "$f")" -e svg   # writes build/<file>.md + build/<file>-N.svg
done
```
(GitHub also displays the Mermaid diagrams directly when browsing the repository.)

### 3.2 Markdown → DOCX → PDF
```bash
cd build
for f in 0*.md 1*.md; do
  pandoc "$f" -o "${f%.md}.docx" --resource-path=..:. --toc
done
soffice --headless --convert-to pdf *.docx            # PDFs next to the DOCX files
# master document
pandoc ../README.md 0*.md 1*.md ../COMPLETENESS_REPORT.md -o RAGOH_COMPLETE_SYSTEM_DOCUMENTATION.docx --resource-path=..:. --toc
soffice --headless --convert-to pdf RAGOH_COMPLETE_SYSTEM_DOCUMENTATION.docx
```
Screenshot paths (`screenshots/...`) are relative to `docs/handover`, hence `--resource-path=..`. Very wide tables may need landscape pages: add `-V geometry:landscape` when using pandoc's PDF engine, or adjust in Word before saving as PDF.

## 4. CSV → XLSX
```bash
python3 - <<'EOF'
import csv, openpyxl
from openpyxl.styles import Font
books = {
  "RAGOH_Technical_Inventory.xlsx": ["components", "api_inventory", "dependencies", "configuration", "database_objects"],
  "Component_Inventory.xlsx": ["components"],
  "API_Inventory.xlsx": ["api_inventory"],
  "Data_Dictionary.xlsx": ["data_dictionary", "database_objects"],
  "Configuration_Inventory.xlsx": ["configuration", "campaign_config_defaults"],
  "System_Closure_Checklist.xlsx": ["system_closure_checklist"],
  "Infrastructure_Cost_Inventory.xlsx": ["infrastructure_cost_inventory"],
}
for book, sheets in books.items():
    wb = openpyxl.Workbook(); wb.remove(wb.active)
    for name in sheets:
        ws = wb.create_sheet(name[:31])
        for row in csv.reader(open(f"reference/{name}.csv", encoding="utf-8")):
            ws.append(row)
        for c in ws[1]: c.font = Font(bold=True)
        ws.freeze_panes = "A2"
    wb.save(f"build/{book}")
EOF
```

## 5. Source code archive
```bash
git clone --mirror https://github.com/Ragojerry/RAGOH.git RAGOH.git
git -C RAGOH.git bundle create ../RAGOH-$(date +%Y%m%d).bundle --all
git bundle verify RAGOH-*.bundle
git clone RAGOH-*.bundle RAGOH-snapshot && (cd RAGOH-snapshot && git archive --format=zip -o ../RAGOH-source-$(git rev-parse --short HEAD).zip HEAD)
```
Keep both the bundle (full history) and the zip (readable snapshot). Restore later with `git clone RAGOH-YYYYMMDD.bundle RAGOH`.

## 6. Database, photos and secrets
Follow Document 14 §2 (CloudShell + Systems Manager session):
- `database/backup.sh` → database dump (`.dump`), `schema.sql`, photos tarball. Record row counts (`SELECT count(*)` for the main tables) in a text file.
- Latest nightly dump: `aws s3 cp s3://ragoh-staging-backups-568898409880/postgres/ragoh-<date>.dump .`
- Secrets: encrypted export of `/ragoh/staging/*` (`gpg --symmetric`). **Never put unencrypted secrets in the archive.** The APK keystore and Firebase file go into a password manager, not the archive folder.
- Last APK: download `ragoh-test.apk` from the `android-test` release.

## 7. Assemble, check and store
```bash
mkdir -p RAGOH_SYSTEM_DOCUMENTATION_ARCHIVE/{00_EXECUTIVE_SUMMARY,01_SYSTEM_ARCHITECTURE/Architecture_Diagrams,02_USER_GUIDES/Screenshots,03_API_DOCUMENTATION/API_Screenshots,04_DATABASE_DOCUMENTATION/{ERD,Database_Scripts},05_INFRASTRUCTURE_AND_DEPLOYMENT,06_SECURITY_AND_INTEGRATIONS,07_TESTING_AND_MAINTENANCE,08_BACKUP_AND_RECOVERY,09_SYSTEM_CLOSURE,10_FUTURE_RECONSTRUCTION,SOURCE_CODE_ARCHIVE,DATABASE_ARCHIVE,CONFIGURATION_ARCHIVE,MASTER_DOCUMENTATION}
# copy each file per the table in §2, then:
cd RAGOH_SYSTEM_DOCUMENTATION_ARCHIVE && find . -type f -exec sha256sum {} \; > SHA256SUMS.txt
```
Checks before storing:
1. Every PDF/DOCX/XLSX opens (open a sample of each; LibreOffice: `soffice --headless --cat file.docx | head`).
2. `grep -rIiE "password=|secret=|BEGIN .*PRIVATE KEY|rgh_[A-Za-z0-9_-]{20}|AKIA[0-9A-Z]{16}"` over the folder finds nothing (encrypted files excluded).
3. `git bundle verify`, `pg_restore --list <dump>`, `tar -tzf <media tarball>` succeed.
4. A test restore into a local PostGIS works (Document 07 §9).
5. Store two copies (encrypted drive + a cloud account you control); note where in the closure checklist.
