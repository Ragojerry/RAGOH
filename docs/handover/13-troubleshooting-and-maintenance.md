# 13 — Troubleshooting and maintenance manual

> All commands run **on the server** in an AWS Systems Manager session (EC2 → `ragoh-staging-server` → Connect → Session Manager) unless marked *CloudShell*, *GitHub* or *phone*. `cd /opt/ragoh` first; prefix Docker commands with `sudo`.
> Evidence labels: **[V]** problem and fix seen in this project's history or code · **[I]** expected from the design.

## 1. Where to look

| What | Where |
|---|---|
| Container status | `sudo docker compose ps` |
| API logs (JSON lines) | `sudo docker compose logs --tail 200 api` · errors only: `sudo docker compose logs api \| grep '"level": "ERROR"'` |
| Web server / certificates | `sudo docker compose logs --tail 100 caddy` |
| Database | `sudo docker compose logs --tail 100 db`; `sudo docker compose exec db psql -U ragoh -d ragoh` |
| Routing | `sudo docker compose logs osrm vroom tiles` |
| Backup / maintenance / integrations | `/var/log/ragoh-backup.log`, `/var/log/ragoh-maintenance.log`, `/var/log/ragoh-integrations.log` |
| Deploy history | GitHub → Actions → Deploy (step "Roll out on the server" prints the last 60 lines of `deploy.sh`) |
| First boot | `/var/log/cloud-init-output.log` |
| Disk / memory | `df -h /`, `free -h`, `sudo docker system df`, `sudo du -sh /opt/ragoh/data/*` |
| Who did what | Dashboard → Audit log |
| Phones | Dashboard → Phones (last seen, app version, crashes) |

## 2. Problems and solutions

### 2.1 Application does not start / site down
| | |
|---|---|
| Symptoms | `https://<host>` times out or shows 502; `/health` fails; deploy smoke test fails |
| Causes | Instance stopped; API container crash-looping (bad env, migration error, out of memory); Caddy down; disk full |
| Diagnose | *CloudShell:* `aws ec2 describe-instances --filters Name=tag:Name,Values=ragoh-staging-server --query 'Reservations[].Instances[].State.Name'` · server: `sudo docker compose ps`, `sudo docker compose logs --tail 100 api`, `df -h /`, `free -h` |
| Fix | Start the instance (EC2 console); `sudo docker compose up -d`; fix `.env` by re-running the Deploy workflow (rewrites `.env` from SSM); free disk: `sudo docker image prune -a` (old API images), check `/opt/ragoh/data` growth; memory: the t3.small has 2 GB + 2 GB swap — stop `osrm` temporarily (`sudo docker compose stop osrm vroom`) or resize to t3.medium (Terraform `instance_type`) |
| Prevent | Uptime check on `/health`; monthly disk review |

### 2.2 Deploy workflow fails
| Step that fails | Cause and fix |
|---|---|
| "Configure AWS credentials": *Not authorized to perform sts:AssumeRoleWithWebIdentity* [V] | OIDC `sub` claim must include numeric ids (`repo:Ragojerry@142389447/RAGOH@1473559633:…`). Update the bootstrap stack parameters if the repo was moved/recreated (fixed in PR #12). |
| "Terraform apply": *iam:TagInstanceProfile not authorized* [V] | Deploy role's inline policy lacked the action (fixed in PR #13 + role policy update). Compare role policy with `infra/bootstrap/github-oidc-role.yaml`. |
| "Third-party images used on the server exist" / pull errors [V] | An image moved (OSRM moved to GHCR, PR #14). Update the image name in `deploy/staging/docker-compose.yml`. |
| "Roll out": *Server never came online in Systems Manager* | Instance stopped or SSM agent down; reboot the instance; check the role `AmazonSSMManagedInstanceCore` |
| "Smoke test": *Server sends … but this build is …* [V] | Old dashboard served (S3 sync skipped same-size `index.html`) — fixed in PR #17 (`--exact-timestamps` + explicit copy). Re-run Deploy. |
| Terraform state lock | A previous run was cancelled: remove the stale `.tflock` object in the state bucket only if no run is active |

### 2.3 API connection errors (dashboard or phone)
Symptoms: "Network error", spinner, phone "Sync failed". Causes: server down (2.1), wrong server address in the app (Settings → Server), expired/invalid certificate (2.11), phone without data. Diagnose: open `https://<host>/health` on the same phone/browser. Fix accordingly; phones retry automatically and keep everything locally.

### 2.4 Database connection failures
| | |
|---|---|
| Symptoms | API logs `OperationalError`, `/health` 500 |
| Diagnose | `sudo docker compose ps db`; `sudo docker compose exec db pg_isready -U ragoh`; `sudo docker compose logs --tail 50 db` |
| Causes / fixes | db container stopped → `sudo docker compose up -d db`; password mismatch after changing `DB_PASSWORD` in SSM (the database keeps the old password) → set it back, or `ALTER USER ragoh PASSWORD '…'` inside psql then redeploy; disk full → free space; corrupted data dir → restore (Document 14) |

### 2.5 Authentication errors
| Message | Meaning / fix |
|---|---|
| "Wrong username or password" (401) | Check username; admin resets password in Admin → Users (signs the user out everywhere) |
| "Too many failed attempts. Try again later." (429) | 5 failures per username+IP in 15 min; wait 15 min (or restart Redis: `sudo docker compose restart redis`) |
| "Account disabled" (403) | Re-enable in Admin → Users |
| "This phone has been blocked…" (423) | Phone blocked on the Phones page; unblock if found |
| Dashboard keeps returning to sign-in | Refresh token expired (30 days) or revoked; sign in again. Collectors are refused on the web by design |
| Admin password unknown | *CloudShell:* `aws ssm get-parameter --name /ragoh/staging/ADMIN_PASSWORD --with-decryption --query Parameter.Value --output text` (only valid if never changed in the app) |
| Phone: "Too many wrong attempts. Sign in again." | 5 wrong PINs; sign in with password (needs internet) |

### 2.6 GPS / location errors (phone)
Symptoms: Home shows "GPS is off" / "Location needed"; gaps in replay (rule R10); no position on the live map. Causes: location off, permission not "Allow all the time", battery saver killing the foreground service (Tecno/Infinix/itel), phone rebooted during a shift (tracking restarts only when the app is opened). Fix: **Open settings** from Home → allow location all the time, disable battery optimisation for RAGOH, keep the app open after reboot. Device events (`gps_off`, `no_permission`, `tracking_restarted`) are visible to supervisors.

### 2.7 Map rendering failures
| Where | Cause | Fix |
|---|---|---|
| Web map grey/blank | No internet to `tile.openstreetmap.org`, or Referer blocked (fixed in PR #15 by `Referrer-Policy`) | Check browser console; CSP allows only the OSM tile host |
| Phone map blank offline | Offline map not downloaded, or routing-data workflow not run (`/api/v1/map/style.json` 404) | Settings → Download offline map; run **Routing data** then **Deploy** |
| `/docs` blank | cdn.jsdelivr.net blocked | Use `/openapi.json` or another network |

### 2.8 Data submission and synchronisation failures
| Symptom | Cause / fix |
|---|---|
| Phone shows records waiting to sync for a long time | No data/network; server down; try **Sync now**; or **Hand data to supervisor** |
| Items in `rejected` (sync response, visible as sync error) | Validation error (e.g. form version deleted, assignment not theirs); check API logs for the reason; records stay on the phone |
| "Send at most 2000 records per push" (413) | Phone batches automatically; if seen, update the app |
| Photo upload "Image larger than 5 MB" / "Only JPEG, PNG or WebP" | Phone compresses photos; check the camera format |
| Stops/flags not updated after sync | Background processing error → API logs; recompute a day: `POST /api/v1/collectors/{id}/day/recompute` (admin/manager) |

### 2.9 File upload / download failures
| Message | Fix |
|---|---|
| "File larger than 20 MB" / "Form file larger than 5 MB" | Split the file |
| Import rows reported with problems | Fix the listed rows (coordinates swapped → outside the country box; unknown `collector` username; duplicate IDs) |
| Work area: "No polygons found", "too detailed", projection errors | Zip the shapefile with its .prj; simplify; GeoJSON must be lon/lat |
| Export: "Export tracks for at most 31 days at a time" | Shorter range |
| Excel/Sheets feed returns 401 | Token switched off/expired → make a new token |

### 2.10 Permission problems
"Not allowed for your role" (403) — wrong role; "… not found" (404) for something that exists — it is outside the user's scope (areas/teams). Fix: Admin → Users (areas for managers) and Admin → Teams (supervisor membership).

### 2.11 SSL / DNS issues
| Symptom | Cause / fix |
|---|---|
| Browser certificate warning | Caddy could not renew (ports 80/443 blocked, rate limits): `sudo docker compose logs caddy`; restart caddy |
| Hostname no longer resolves | sslip.io outage, or the Elastic IP changed (new hostname = new IP with dashes); use an own domain (Terraform `domain_name`) |
| After changing domain | DNS A record must point to the Elastic IP before deploying |

### 2.12 Performance problems
| Symptom | Diagnose | Fix |
|---|---|---|
| Slow pages | `top`, `free -h`, `sudo docker stats` | t3.small CPU credits exhausted → t3.medium; restart heavy containers |
| Slow replay/analytics | `EXPLAIN ANALYZE` in psql; table sizes (`database/sample_queries.sql` §10) | Run retention; `VACUUM ANALYZE`; check indexes from migration 0007 |
| Database growing | GPS partitions | Retention job runs nightly (check `/var/log/ragoh-maintenance.log`) |

## 3. Routine maintenance

| Frequency | Task | How |
|---|---|---|
| Daily (automatic) | Backup, retention, flags, alerts, integrations | cron (Document 08 §2) — check the logs weekly |
| Weekly | Check backups exist; check disk space; check Integrations status; review high flags and Phones crashes | *CloudShell:* `aws s3 ls s3://ragoh-staging-backups-568898409880/postgres/ \| tail -3`; server `df -h /` |
| Monthly | Routing data refresh (automatic on the 2nd) then **Deploy**; review AWS bill; `sudo docker image prune -a`; OS updates (`sudo dnf upgrade -y` then reboot in a quiet hour) | |
| Quarterly | Test a restore into a scratch database (Document 14); update dependencies via PR (Dependabot not configured); rotate data tokens | |
| Yearly | Data tokens expire (1 year) — renew; review user accounts and disable leavers; review retention settings | |
