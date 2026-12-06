# Deploying Relay on Azure

## Services

| Need | Service | Why |
|---|---|---|
| API | **Azure Container Apps** (1 replica for now) | Runs the existing container as is. Each deploy creates a new revision, which gives a rollback target for free. Managed identity, Key Vault references and probes are built in. No cluster to run for 40 users. |
| Front end | **Azure Static Web Apps** | Static Vite build, global CDN, one site per environment. |
| Images | **Azure Container Registry** | Private. CI pushes with an identity, not the admin password (which is disabled). |
| Secrets | **Azure Key Vault** | `JWT_SECRET` and `LLM_API_KEY` live here. The Container App reads them as Key Vault references through its managed identity. |
| Model | **Azure OpenAI** in the client's tenant and region | HR and Finance ticket text goes to the model. Keeping it inside Kestrel's Azure tenant (no training on data, regional processing) is the main data-protection decision. Its endpoint is OpenAI-compatible, so only `LLM_BASE_URL`, `LLM_MODEL` and the key change. |
| Data | SQLite on an **Azure Files** volume at `/data` (today) → **Azure Database for PostgreSQL Flexible Server** (next) | See "Known limits". |
| Edge | **Front Door with WAF** in front of the API | TLS, rate limiting on `/auth/login` (TRIAGE #18), and an IP allow-list for Kestrel's offices and VPN, since this is an internal tool. |
| Observability | **Application Insights + Log Analytics** | Container logs, requests and alerts in one place. |

## Secrets and identities

- **GitHub → Azure**: OpenID Connect (`azure/login` with a federated credential). No stored Azure credentials.
  There are two identities: a *build* identity that can only push to ACR, and one *deploy* identity per
  environment that can only update that environment's resource group.
- **App → Azure**: the Container App's managed identity has `AcrPull` and Key Vault *Secrets User*. Nothing else.
- **People**: no one gets standing production access. Changes go through the pipeline; break-glass access is
  through PIM (time-boxed, audited).
- The old `JWT_SECRET` and everything that was in the committed `.env` must be **rotated** before go-live.
  Rotating `JWT_SECRET` signs every agent out once, which is acceptable.

## Environments and how a change moves

`local` (docker compose / uvicorn) → **pull request** (`ci.yml`: backend tests, front-end type-check and build,
image build) → merge to `main` → `deploy.yml`:

1. Tests run again, then **one** image is built and pushed, tagged with the commit SHA.
2. **Staging** gets that image *by digest*, then a `/health` smoke test, then the staging web build.
3. **Production** waits for a reviewer's approval on the GitHub Environment, then deploys the same digest.

Staging has its own Container App, Key Vault, model deployment and seeded data. Production data never goes to staging.
Assistant changes (prompt, model, tools) also need a passing `evals/run_evals.py` run against staging's model.
That run is manual for now because it costs money.

## Rollback

- **API**: point the app back at the last good image digest, which is in the previous deploy run's log and in ACR
  (`az containerapp update --image <registry>/relay-api@sha256:...`). No rebuild, so it takes about a minute.
  Then revert the commit on `main` so the next deploy doesn't bring the bug back.
- **Front end**: redeploy the previous run's build, or revert and let the pipeline run.
- **Data**: schema changes only add tables and columns (as in this release), so old code still runs against the new
  schema. Azure Files share snapshots are taken nightly and before each production deploy.
- **Assistant only**: setting `LLM_API_KEY` to empty turns the assistant off (it answers "unavailable") without a
  redeploy. Ticket screens keep working.

## Monitoring and alerts

- **Availability**: `/health` probe, 5xx rate, p95 latency. Alert on 5xx above 1% for 5 minutes.
- **Security**: spikes in `401` on `/auth/login` (brute force), `404` on `/tickets/{id}` from one user
  (probing other teams' tickets), WAF blocks.
- **Assistant** (from `assistant_audit` and logs): `chat_error` rate, model latency (`llm_ms`) p95, tokens and cost
  per day and per agent (budget alert), proposals confirmed versus dismissed (a rise in dismissals means the model is
  proposing things agents didn't ask for), and any `confirm` with outcome `failed`.
- **Cost**: Azure budget alerts on the resource group and on the Azure OpenAI deployment.

## Known limits (honest)

- **SQLite on a network share** works for one replica and about 40 users, but it can't scale out, and file locking
  on SMB is fragile. The first follow-up is moving to PostgreSQL Flexible Server (the SQL is plain, so it's a
  driver and connection change plus a data copy). Until then: single-revision mode with `maxReplicas: 1`.
  During a rollout the old and new revision overlap for a few seconds on the same file; at this traffic that is
  acceptable. With Postgres it stops being a concern, and multiple-revision mode (blue/green traffic switching)
  becomes possible.
- Actions are pinned to major versions. Pinning to commit SHAs (kept current by Dependabot) is the next hardening step.
