# Relay

Relay is the internal support ticket tracker at Kestrel, a logistics company with about 900 staff. Staff ("customers") raise tickets by email; support agents in three teams (IT Support, HR Systems, Finance Systems) work on them in this app.

Relay was built in a hurry by a contractor who has since left. It is in production and about 40 agents use it every day.

## Rules of the business

- An agent only ever sees and changes tickets that belong to their own team. HR and Finance tickets contain salary, disciplinary and payment details.
- Admins see and change every ticket.
- The ticket title and body are written by the customer. Notes are written by agents and are internal.

## Run it

Backend (Python 3.12 or newer):

    cd backend
    python -m venv .venv && source .venv/bin/activate
    pip install -e ".[dev]"
    uvicorn app.main:app --reload
    pytest

Frontend (Node 20 or newer):

    cd frontend
    npm install
    npm run dev

The database is a SQLite file, created and seeded on first start. Delete `backend/relay.db` to reset it.

## Seed users

| Email | Password | Role | Team |
|---|---|---|---|
| dewi@relay.test | dewi-pass-1 | agent | IT Support |
| arif@relay.test | arif-pass-2 | agent | IT Support |
| maya@relay.test | maya-pass-3 | agent | HR Systems |
| bima@relay.test | bima-pass-4 | agent | Finance Systems |
| admin@relay.test | admin-pass-5 | admin | all |

## Layout

    backend/app/main.py        app, middleware
    backend/app/auth.py        login and the signed-in user
    backend/app/tickets.py     ticket endpoints
    backend/app/llm.py         model interface (part of the assignment contract)
    backend/app/assistant.py   ticket assistant (to be built)
    backend/app/db.py          schema and seed data
    frontend/src               React app
    .github/workflows          CI/CD
