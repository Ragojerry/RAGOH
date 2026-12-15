# 14 — Backup, restoration and disaster recovery

> Evidence labels: **[V]** verified in code/config · **[I]** inferred · **[C]** needs confirmation. **RTO/RPO are not defined anywhere in the project; the values below are recommendations.**

## 1. What must be preserved

| Asset | Where it lives now | Current backup [V] | Gap |
|---|---|---|---|
| Source code (incl. docs, infrastructure, workflows) | GitHub `Ragojerry/RAGOH` (public), local clones | GitHub only | Keep an offline copy (git bundle) |
| Database (all application data, incl. GPS, surveys, original XLSForms) | `/opt/ragoh/data/postgres` on the server | **Nightly pg_dump 02:15 UTC → S3 `ragoh-staging-backups-568898409880/postgres/`, kept 30 days** | No versioning/object lock; deletable from the server |
| Photos | `/opt/ragoh/data/media` on the server | **None** | Must be copied manually before any shutdown |
| Spatial data | In the database (boundaries, points, tracks, work areas) | With the database | — |
| Routing/offline-map data | S3 routing bucket and `/opt/ragoh/data/osrm`, `/tiles` | Re-buildable by the Routing data workflow | None needed (derived from public data) |
| TLS certificates | `/opt/ragoh/data/caddy` | None | Re-issued automatically; no need to keep |
| Configuration (non-secret) | Repository (`deploy/`, `infra/`, `backend/app/core/defaults.py`), project settings in the database | Git + database | — |
| Secrets / environment values | SSM Parameter Store `/ragoh/staging/*`; `/opt/ragoh/.env` (copy) | None outside SSM | Export to a password manager before closure |
| GitHub secrets (APK keystore, Firebase file) | GitHub (write-only) | None (cannot be read back) | Owner must hold the original files [C] |
| Infrastructure definition | Terraform + CloudFormation in the repo; Terraform state in `ragoh-tfstate-…` (versioned) | Git; S3 versioning | — |
| APK builds | GitHub release `android-test`; Actions artifacts (expire) | — | Keep the last APK with the archive |
| DNS / domain | sslip.io (derived from the IP) | n/a | If an own domain is added, record the registrar |

## 2. Backup procedures

### 2.1 Database (on the server, any time)
```bash
cd /opt/ragoh
sudo docker compose exec -T db pg_dump -U ragoh -Fc ragoh > /tmp/ragoh-$(date +%Y%m%d-%H%M).dump
sudo docker compose exec -T db pg_dump -U ragoh --schema-only ragoh > /tmp/ragoh-schema.sql
aws s3 cp /tmp/ragoh-*.dump s3://ragoh-staging-backups-568898409880/manual/ --region eu-north-1
```
Or the script `database/backup.sh s3://ragoh-staging-backups-568898409880/manual` (database + schema + photos).

### 2.2 Photos
```bash
sudo tar -czf /tmp/ragoh-media-$(date +%Y%m%d).tar.gz -C /opt/ragoh/data media
aws s3 cp /tmp/ragoh-media-*.tar.gz s3://ragoh-staging-backups-568898409880/manual/ --region eu-north-1
```
Note: objects in the backups bucket outside `postgres/` are also expired after 30 days by the lifecycle rule (it applies to the whole bucket). **Download archive copies to long-term storage** (§2.5).

### 2.3 Configuration and secrets (CloudShell)
```bash
aws ssm get-parameters-by-path --path /ragoh/staging --with-decryption --region eu-north-1 \
  --query 'Parameters[].[Name,Value]' --output text > ragoh-ssm-secrets.txt     # SENSITIVE: encrypt, then delete
gpg --symmetric --cipher-algo AES256 ragoh-ssm-secrets.txt && shred -u ragoh-ssm-secrets.txt
```
Also export the project settings: Dashboard → Admin → Projects (they are in the database dump).

### 2.4 Source code
```bash
git clone --mirror https://github.com/Ragojerry/RAGOH.git && cd RAGOH.git && git bundle create ../RAGOH-$(date +%Y%m%d).bundle --all
git bundle verify ../RAGOH-*.bundle
```

### 2.5 Long-term copies
Download the dump, media tarball, encrypted secrets, git bundle and last APK to two places (e.g. encrypted external drive + a cloud storage account you keep). Record SHA-256 checksums (`sha256sum *`).

### Frequency and retention
| Item | Current | Recommended |
|---|---|---|
| Database | Nightly, 30 days | Nightly, 30 days + monthly copies kept 1 year + one copy at closure kept indefinitely |
| Photos | Never | Nightly sync to the media bucket; one copy at closure |
| Secrets | — | At closure and after any change |
| Code | Continuous (GitHub) | Git bundle at closure |

## 3. Restoration process

### 3.1 Restore onto the existing server
`database/restore.sh <dump> [<media tarball>]` — stops the API, recreates the database, restores, extracts photos, starts the API (migrations bring an older dump up to date), checks `/health`.

### 3.2 Full disaster recovery (server or AWS account lost)
```mermaid
flowchart TD
  D1["Get: git bundle / GitHub repo,<br/>latest DB dump, media tarball,<br/>encrypted secrets"] --> D2["AWS account: bootstrap stack<br/>+ GitHub variables (Doc 08 §4)"]
  D2 --> D3["Optional: put old secrets back in SSM<br/>(same JWT_SECRET keeps phone sessions valid;<br/>DB_PASSWORD will be set on the new DB)"]
  D3 --> D4["Run Deploy → new empty server"]
  D4 --> D5["Copy dump + media to the server<br/>(S3 + Session Manager)"]
  D5 --> D6["restore.sh dump media"]
  D6 --> D7["Run Routing data → Deploy"]
  D7 --> D8["Verify (§4); tell users the new URL<br/>if the IP/hostname changed"]
```
Steps in detail:
1. Re-create infrastructure (Document 08 §4). If the old Elastic IP is gone, the hostname changes (`<new-ip>.sslip.io`); phones must be told the new server address (Settings → Server) unless an own domain was used.
2. Before the first deploy, optionally restore `/ragoh/staging/JWT_SECRET`, `ADMIN_PASSWORD`, `DEMO_PASSWORD` from the encrypted export (a new `DB_PASSWORD` is fine because the restore creates a new database).
3. After the server is up: upload the dump/media to the deploy or backups bucket, then on the server `aws s3 cp … /tmp/` and run `restore.sh`.
4. The demo seed runs at every start; with a restored real database set `RAGOH_SEED_DEMO=false` first (compose file) to avoid adding demo data.

## 4. Recovery verification
- `/health` ok; `/version` shows the expected commit.
- Row counts match the source (`SELECT count(*)` on users, visit_points, submissions, gps_points — record them at backup time).
- Sign in as admin; open Live map, a Route replay, Form data summary for a known form; photos present on disk (`ls /opt/ragoh/data/media | wc -l`).
- A phone syncs successfully.
- Next morning: a new nightly backup appears in S3.

## 5. RTO and RPO
| | Current (derived, not configured) | Recommended |
|---|---|---|
| **RPO** (data loss) | Up to 24 h for the database (nightly dump); **total loss** for photos; phones keep unsynced work locally, so field data not yet synced is not lost | ≤ 24 h database and photos (nightly sync); ≤ 1 h if used for a real campaign (WAL archiving or managed RDS with PITR) |
| **RTO** (time to restore) | ~1–2 h for an experienced person: 15 min Terraform/deploy + restore time + 25 min routing data (optional) | ≤ 4 h during a campaign |

## 6. Renewals and third-party dependencies
| Item | Renewal |
|---|---|
| TLS certificate | Automatic by Caddy every ~60 days while the server runs; nothing to do after a shutdown |
| Domain | None owned (sslip.io). If an own domain is registered later, track its renewal date |
| Data tokens | Expire after 1 year |
| GitHub, AWS, Expo, Firebase accounts | Keep owner access (Document 15 checklist) |
| Docker images | Pinned except `go-pmtiles:latest`; old tags can disappear from registries (as OSRM's did) — keep exported images if exact reproducibility matters (`docker save`) |
