# Triage

Everything I found while taking over Relay, worst first. **Fixed** items have a regression
test where one makes sense (`backend/tests/test_tickets.py`). Each of those tests fails on the code as it was handed over and passes now.

Severity: **Critical** = anyone can read or change data they should not, today. **High** = serious
under realistic conditions. **Medium** = weakens defences or reliability. **Low** = hygiene.

| # | Where | Severity | What could happen | Status |
|---|---|---|---|---|
| 1 | `auth.py` `get_current_user` | Critical | JWT signature was never checked (`verify_signature: False`). Anyone can mint a token with `sub: 5` and become admin. | **Fixed**: verify with HS256, require `sub` and `exp`. Test: `test_forged_token_is_rejected` |
| 2 | `auth.py` `X-User-Id` header | Critical | Any request with `X-User-Id: 5` is treated as admin. No password needed. | **Fixed**: removed. If the old mobile client still needs it, it must sign in like the web app. Test: `test_old_user_id_header_is_not_a_login` |
| 3 | `tickets.py` get / notes / close | Critical | No team check. An IT agent can read salary and disciplinary tickets, and add notes to or close tickets of any team. This breaks the first business rule. | **Fixed**: one function, `load_ticket_for(user, id)`, is used by every endpoint and by the assistant. Another team's ticket returns 404, so ticket ids can't be probed. Tests: `test_agent_cannot_read_other_team`, `test_agent_cannot_change_other_team` |
| 4 | `tickets.py` `/tickets/search` | Critical | SQL injection through `q` (f-string SQL). Bypasses the team filter and can read the `users` table. | **Fixed**: parameterised query, shared with the list endpoint. Test: `test_search_is_not_injectable` |
| 5 | `config.py`, `deploy.yml`, `backend/.env` | Critical | The production JWT secret is in source, in the workflow and in a committed `.env`. Anyone with repo access can forge tokens even after fix 1. | **Fixed in code**: no default secret (random per process if unset), `.env` removed, `.env.example` added. **Action for the client**: rotate `JWT_SECRET` and every value that was in `.env`, because they stay in git history. |
| 6 | `TicketDetail.tsx` | Critical | Stored XSS: the customer-written body is rendered with `dangerouslySetInnerHTML`. Seed ticket 6 already sends the agent's token to an outside host. | **Fixed**: the body renders as text (`pre-wrap`). Customer bold and links are lost; see 17. Checked in the browser: ticket 6 shows the payload as text. |
| 7 | `main.py` request logging | High | Every request logs all headers and the body: bearer tokens, login passwords, HR/Finance ticket text. | **Fixed**: logs only method, path, status and duration. |
| 8 | `main.py` error handler, `debug=True` | High | Any 500 sends the stack trace to the caller (paths, SQL, code). | **Fixed**: generic 500 to the client, full trace in the server log. |
| 9 | `.github/workflows/deploy.yml` | High | `pytest \|\| true` means tests can never fail the build. Deploy does not depend on tests. Every push to `main` goes straight to production. | Part C |
| 10 | `.github/workflows/deploy.yml` | High | Secret in plain text, ACR admin password, long-lived `AZURE_CREDENTIALS`, mutable `:latest` tag (no rollback target). | Part C |
| 11 | `backend/Dockerfile` | High | `python:latest` (unpinned), runs as root, `--reload` in production, `COPY . .` bakes `.env` and the local `relay.db` into the image. | Part C |
| 12 | `main.py` CORS | Medium | `allow_origins=["*"]` with credentials: any website can call the API from an agent's browser. | **Fixed**: origins from `CORS_ORIGINS`, methods and headers limited. |
| 13 | `auth.py` token lifetime | Medium | 30-day tokens. A stolen token works for a month and can't be revoked. | **Fixed**: 8 hours (`JWT_TTL_HOURS`). Role and team are now always read from the DB, not trusted from the token. |
| 14 | `tests/test_tickets.py` | Medium | The only access-control test was skipped as "flaky". It was failing because the bug was real. | **Fixed**: unskipped and rewritten to sign in with real tokens. |
| 15 | `db.py` `hash_password` | Medium | Unsalted MD5. If the DB leaks, every password is cracked within minutes. | **Deferred**: needs a rehash-on-login migration. It becomes exploitable only once the DB leaks, and 1–5 closed the ways in. First item for the next day. |
| 16 | `App.tsx`, `api.ts` | Medium | Token in `localStorage`, readable by any script on the page. | **Deferred**: much lower impact once 6 is fixed. Moving to an httpOnly cookie changes auth and needs CSRF protection. |
| 17 | `TicketDetail.tsx` | Low | Customers lose bold and links in ticket bodies (side effect of 6). | **Deferred**: add a sanitiser (DOMPurify, strict allow-list) if the client misses it. |
| 18 | `auth.py` `/auth/login` | Medium | No rate limit or lockout: passwords can be brute-forced online. | **Deferred**: belongs at the edge (Azure Front Door / APIM rate limit) more than in app code. See DEPLOYMENT.md. |
| 19 | `tickets.py` endpoints | Medium | Handlers were `async def` doing blocking SQLite and `urllib` calls, so one slow webhook froze the whole API. | **Fixed**: changed to plain `def`; FastAPI runs them in a thread pool. |
| 20 | `tickets.py` `_notify` | Medium | Webhook errors are swallowed silently, with no retry. Closures can be lost downstream without anyone knowing. | **Deferred**: needs an outbox table or a queue. Unclear who consumes it; asking the client. |
| 21 | `db.py` SQLite | Medium | One file, one writer. Can't run more than one replica; data lives on whatever disk the container has. | **Deferred**: one replica on a mounted volume for now; Postgres is the next step (DEPLOYMENT.md). |
| 22 | `tickets.py` input validation | Low | Any `status` string, empty or unbounded notes and reasons, closing an already-closed ticket overwrote its reason. | **Fixed**: `status` limited to open/closed, length limits, 409 on re-close. |
| 23 | `api.ts` | Low | Search text was not URL-encoded (`&`, `#` broke search). No `r.ok` checks, so a failed request rendered as empty data. API URL hardcoded to localhost. | **Fixed**: one `request()` helper (checks errors, signs out on 401), `encodeURIComponent`, `VITE_API_URL`. |
| 24 | `llm.py` `OpenAICompatibleClient` | Medium | No timeout, no HTTP status check. A provider error surfaces as a `KeyError`. | Part B (the class may change; the contract types stay). |
| 25 | `db.py` seed ticket 7 | Info | The ticket body contains instructions aimed at the AI assistant (prompt injection). | Part B: the assistant can only *propose* changes; the agent confirms. |
| 26 | Data flow to the LLM | High | HR and Finance ticket text would be sent to a third-party model provider. | Part B scopes what the model sees to the agent's own team. DEPLOYMENT.md recommends Azure OpenAI in the client's tenant. |
| 27 | `docker-compose.yml` | Low | Uses `env_file: backend/.env`, which no longer exists. | Part C |
