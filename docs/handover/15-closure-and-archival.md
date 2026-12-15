# 15 — System closure and digital archival

> **Nothing has been shut down, deleted, cancelled or modified.** This is a plan for the owner's decision. Every action in §4 needs the owner's explicit approval.
> Inputs: `reference/system_closure_checklist.csv` (19 steps with commands) and `reference/infrastructure_cost_inventory.csv` (every paid item, estimates). Evidence labels: **[V]** verified in code · **[I]** inferred · **[C]** confirm in AWS/GitHub.

## 1. Situation
- One environment (staging) on AWS eu-north-1; no production; **demo and test data only** (owner, 15 Dec 2026).
- Running cost estimate (AWS list prices, not the actual bill): **about USD 22–23 per month**, of which the server is ~USD 16, the public IP ~USD 3.65, the disk ~USD 2.5, images ~USD 0.6, storage a few cents. Confirm with Cost Explorer (Document 08 §6 command).
- Everything except data and secrets can be re-created from the repository by the Deploy and Routing data workflows (Documents 08, 09).

## 2. Pre-closure checklist (summary)
| # | Item | Status |
|---|---|---|
| 1 | Source code backed up (git bundle, 2 copies) | Owner |
| 2 | Documentation generated | **Done** (this `docs/handover` set) |
| 3 | Database dump and schema archived (demo/test data) | Owner — optional for demo data, recommended as a restore test |
| 4 | Photos archived (`/opt/ragoh/data/media`, not in nightly backups) | Owner |
| 5 | Environment variables / secrets exported encrypted | Owner |
| 6 | API specification saved | **Done** (`reference/openapi.yaml`) |
| 7 | Integrations documented; live settings noted | Documented; owner to note live settings |
| 8 | Server configuration preserved | In git; optional copy of `/opt/ragoh` files |
| 9 | Deployment scripts archived | **Done** (in git) |
| 10 | Credentials and ownership (AWS, GitHub, Expo/Firebase, APK keystore) | Owner |
| 11 | Domain/DNS documented | **Done** (no owned domain; sslip.io) |
| 12 | SSL renewal documented | **Done** (automatic; nothing to keep) |
| 13 | Subscriptions and billing identified | Estimates done; owner to confirm actual bill |
| 14 | Backup integrity verified | Owner (`pg_restore --list`, scratch restore) |
| 15 | Restore tested where feasible | Owner (local PostGIS restore) |
Details and commands per step: `reference/system_closure_checklist.csv`.

## 3. Closure options

| | **A. Complete shutdown** after verified archival | **B. Minimal-cost suspension** | **C. Keep code and backups, terminate paid hosting** |
|---|---|---|---|
| What happens | Destroy all AWS resources created for RAGOH (server, IP, disk, ECR, buckets, parameters, roles, bootstrap stack, state bucket) | Stop the EC2 instance; keep everything else | Destroy the Terraform-managed resources (server, IP, disk, ECR, deploy/routing/media buckets); keep: GitHub repo, the bootstrap stack (OIDC role + Terraform state bucket — free), an archive copy of backups (in S3 or offline), SSM parameters (free) |
| Monthly cost after | ~USD 0 | **~USD 7** (disk + public IP + images + storage) | **< USD 0.20** (or 0 if archives are kept offline) |
| Restart effort | Highest: re-run the bootstrap stack, set repo variables, Deploy, Routing data, restore data | Lowest: start the instance (same IP, same hostname, everything in place) — minutes | Low: run Deploy (Terraform re-creates the server; new IP → new hostname), Routing data, restore the archive — 1–2 hours |
| Risks | Lose the ability to redeploy quickly; must re-create IAM trust; nothing left to restore from except your own copies | Keeps paying; server unpatched while stopped (patch on restart); data still only on one disk | Hostname changes on restart (phones need the new server address unless an own domain is used) |
| Data safety | Depends entirely on the offline archive | Data stays on the disk (single copy) + 30-day backups (which **expire**: no new backups while stopped) | Archive copies (offline + optional S3 archive bucket without expiry) |

**Recommendation: Option C.** The data is demo/test only, everything else is reproducible from code, and keeping the free pieces (repository, OIDC role, Terraform state, SSM parameters) makes a restart a matter of re-running workflows. Option B only makes sense for a pause of a few weeks; note that nightly backups stop while the instance is stopped and existing ones expire after 30 days.

### What can be terminated vs. preserved (Option C)
| Terminate (after the archive is verified) | Preserve |
|---|---|
| EC2 instance `ragoh-staging-server` + its EBS volume | GitHub repository (consider making it private), release `android-test` APK (or a local copy) |
| Elastic IP `ragoh-staging-ip` (charged even when idle) | CloudFormation stack `ragoh-bootstrap`: OIDC provider, role `ragoh-github-deploy`, state bucket `ragoh-tfstate-…` (free / cents) |
| ECR repository `ragoh-api` and images | SSM parameters `/ragoh/staging/*` (free; or delete after the encrypted export) |
| S3 buckets: deploy, routing, media (and backups **after** copying the archive out — its lifecycle deletes objects after 30 days anyway) | AWS Budget alarm (free) |
| Security group, server IAM role/instance profile | Accounts: AWS, GitHub, Expo/Firebase; APK keystore; encrypted secrets file; archive copies |

## 4. Execution plan (only after explicit approval — not done)

### Option C — steps
1. **Archive** (no approval needed, read-only): run checklist items 1, 3, 4, 5, 10, 14, 16. Store copies in two places with checksums.
2. **Freeze deploys:** ensure no PR is merged during closure (a merge to `main` would re-create resources).
3. **Destroy Terraform-managed resources.** There is no destroy workflow in the repository. Two ways:
   - *Preferred:* add a manual workflow (via PR) running `terraform destroy` with the same OIDC role and state; because buckets/ECR are not `force_destroy`, empty them first (`aws s3 rm s3://<bucket> --recursive`; `aws ecr batch-delete-image` or `force_delete`).
   - *Manual (AWS console/CloudShell):* terminate the instance, release the Elastic IP, delete the ECR repository (with images), empty and delete the deploy/routing/media(/backups) buckets, delete the security group, server role and instance profile. Then the Terraform state is stale — delete `staging/terraform.tfstate` from the state bucket (or keep it and run `terraform apply` later, which would try to re-create everything; that is fine).
4. **Optionally** keep one S3 "archive" location without lifecycle (e.g. a new bucket `ragoh-archive-<account>` with versioning) for the dump and media tarball.
5. **Check billing** after 2–3 days (Cost Explorer): only S3 cents (if any) remain.
6. Update `docs/PROGRESS.md` with "closed on <date>, option C" (PR).

### Option B — steps
1. Archive as above (backups stop while stopped).
2. EC2 console → `ragoh-staging-server` → Instance state → **Stop** (not terminate).
3. To resume: **Start**; the Elastic IP keeps the same hostname; run **Deploy** to update containers and OS patches (`sudo dnf upgrade` in a session).

### Option A — steps
Option C steps, plus: delete the backups and state buckets (after copying), the SSM parameters, the CloudFormation stack `ragoh-bootstrap` (its state bucket is retained by policy — delete it manually), the GitHub OIDC provider in IAM (if nothing else uses it), the Budget; optionally archive or delete the GitHub repository and the Expo/Firebase projects.

## 5. Archive contents (what to keep)
See `ARCHIVE_BUILD_PLAN.md` for the folder structure and how to build it. Minimum set: git bundle; `docs/handover` (in the bundle); database dump + schema + row counts; media tarball; encrypted secrets export; APK keystore + passwords (password manager); last APK; checksums file; a note of the closure option and date.
