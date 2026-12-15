# Sanitised configuration templates

| File / item | Real location | Notes |
|---|---|---|
| `server.env.example` | `/opt/ragoh/.env` on the server (written by `deploy/staging/deploy.sh` from SSM) | Values come from SSM Parameter Store `/ragoh/staging/*` |
| `backend-local.env.example` | `backend/.env` (git-ignored) | Local development and tests |
| Server stack | `deploy/staging/docker-compose.yml`, `Caddyfile`, `vroom-config.yml` (in git) | Used as-is on the server |
| Infrastructure | `infra/terraform/envs/staging/*.tf`, `infra/bootstrap/github-oidc-role.yaml` (in git) | No `*.tfvars` are used; variables have defaults |
| Cron jobs | Written by `deploy/staging/deploy.sh` into `/etc/cron.d/ragoh-backup` and `/etc/cron.d/ragoh-maintenance` | |
| Per-project settings | Database `campaigns.config` (overrides of `backend/app/core/defaults.py`) | Edit in Admin → Projects |

## GitHub repository variables (Settings → Secrets and variables → Actions → Variables)
| Name | Example / meaning |
|---|---|
| `AWS_ROLE_ARN` | `arn:aws:iam::<account>:role/ragoh-github-deploy` |
| `AWS_REGION` | `eu-north-1` |
| `TF_STATE_BUCKET` | `ragoh-tfstate-<account>-eu-north-1` |
| `RAGOH_API_URL` | `https://<host>` — default server compiled into the APK |
| `EXPO_PROJECT_ID` | Expo project id (push) |

## GitHub repository secrets (values cannot be read back — keep the originals)
| Name | What |
|---|---|
| `ANDROID_KEYSTORE_B64` | `base64 -w0 ragoh-release.keystore` |
| `ANDROID_KEYSTORE_PASSWORD` | keystore password |
| `ANDROID_KEY_ALIAS` | e.g. `ragoh` |
| `GOOGLE_SERVICES_JSON_B64` | `base64 -w0 google-services.json` (Firebase, push) |

## SSM parameters (SecureString, region eu-north-1)
`/ragoh/staging/DB_PASSWORD`, `JWT_SECRET`, `ADMIN_PASSWORD`, `DEMO_PASSWORD` (created by Terraform); optional `SENTRY_DSN`, `ES_API_KEY`, `DHIS2_PASSWORD`, `DIGIT_PASSWORD`, `WEBHOOK_SECRET`, `DIGIT_CLIENT_AUTH` (created by hand).
