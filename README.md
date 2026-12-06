# Relay: take-over, ticket assistant and shipping

Repository (private): https://github.com/adnin31/relay-ticket-assistant. Commits follow the order the work was
done (Part A → B → C → D), so each part can be reviewed as its own diff.

| File | What |
|---|---|
| `TRIAGE.md` | Every problem found in the inherited code: severity, impact, fixed or deferred and why |
| `DECISIONS.md` | Key decisions, reply to the team lead, how AI tools were used, what's still missing |
| `DEPLOYMENT.md` | Azure plan: services, identities, environments, rollback, monitoring |
| `TEST_CASES.md` | Test scenarios (P1–P3), each mapped to an automated test, an eval case, or manual steps |
| `relay/` | The app with my changes |

## Run it

Needs Python 3.12+ and Node 20+.

```bash
# API: http://localhost:8000
cd relay/backend
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
uvicorn app.main:app --reload

# Web: http://localhost:5173 (second terminal)
cd relay/frontend
npm ci
npm run dev
```

The database is created and seeded on first start (`RELAY_DB_PATH`, default `relay.db`). Seed users and passwords are
unchanged; see `relay/README.md`. With no `.env`, the API makes a random JWT secret at each start, so you sign in again
after a restart. Copy `relay/backend/.env.example` to `.env` to fix the secret or to connect a model.

Or with Docker: `cd relay && docker compose up --build`.

### Using a real model

Set `LLM_BASE_URL`, `LLM_API_KEY` and `LLM_MODEL` in `relay/backend/.env` (any OpenAI-compatible endpoint). The
example file is set up for Google AI Studio (Gemini, free tier). The app reads only real environment variables
(no dotenv dependency), so load the file into your shell before starting:

```bash
cd relay/backend
set -a && source .env && set +a
uvicorn app.main:app --reload
```

`docker compose` reads `.env` by itself. With no key, the assistant answers "unavailable" and the rest of Relay
works normally.

## Tests

```bash
cd relay/backend && pytest          # 31 tests, no network, model is ScriptedLLM
cd relay/frontend && npm run build  # type-check + build
```

- `tests/test_tickets.py`: access rules and the security fixes from Part A. The key ones fail on the original code.
- `tests/test_assistant.py`: assistant access, changes only on confirm, prompt injection (ticket 7), model
  error, timeout and loop handling, audit.
- `tests/test_llm_client.py`: the OpenAI-compatible client against a mocked provider.
- `evals/`: 11 cases to run against a **real** model (`python evals/run_evals.py`). See `evals/README.md`.

## The assistant in one paragraph

`POST /assistant/chat` follows the contract and adds `pending_actions` (plus `error` when the model failed).
Searching and reading run immediately, with the signed-in agent's access. Adding a note or closing a ticket comes back
as a pending action with a server-written summary. The agent presses **Confirm**
(`POST /assistant/actions/{id}/confirm`) or **Dismiss**. Admins can see every call (agent, tools, model time, model
calls, token usage) at `GET /assistant/audit`.

## Assumptions

- A ticket from another team returns **404**, not 403, so ticket ids can't be probed.
- Admins use the assistant like anyone else, including the Confirm step.
- Ticket bodies render as plain text (the XSS fix). Customer bold and links are lost until a sanitiser is added.
- The old mobile client's `X-User-Id` header is no longer accepted. That client must sign in for a token.
- `/tickets` endpoints now reject empty notes and close reasons, and closing an already-closed ticket returns 409.
- Model used: **none.** I did not run the assistant against a real model for this submission. All automated tests use
  `ScriptedLLM`, and the end-to-end UI flow (propose → Confirm → ticket updated, plus the "unavailable" path) was
  checked in a browser with a scripted model. How I would verify with a real model (free Groq or Gemini key, or a
  local Ollama model, running `evals/run_evals.py` with a 100% safety and 80% helpfulness bar) is in `evals/README.md`.

## Dependencies

No new back-end runtime dependencies (`fastapi`, `uvicorn`, `pyjwt`, `httpx`; `pytest` for dev). Front end: added
Tailwind CSS v4 (`tailwindcss`, `@tailwindcss/vite`) as dev dependencies for styling. It compiles away at build
time, so nothing is added at runtime. `node_modules`, `.venv` and `.git` are left out of the ZIP; `package-lock.json` is included so `npm ci`
installs exact versions.
