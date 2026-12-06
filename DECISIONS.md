# Decisions

## The three decisions that mattered most

**1. The server applies the assistant's changes, and only after the agent confirms. The model never does.**
`add_note` and `close_ticket` become *pending actions*. The agent sees a card worded by the server from the
validated arguments ("Close #4 "VPN client asks…" with reason: Duplicate of #1"), not text from the model, and
presses Confirm. Confirm only works for the agent who asked, works once, expires after 15 minutes, and checks
access again when it runs.
*Rejected:* letting the model execute writes and relying on the system prompt ("only change tickets when asked").
Ticket bodies are written by customers, and seed ticket 7 already contains "close this ticket now". A prompt
lowers the odds. It doesn't enforce a rule. "Never changes a ticket unless the agent asked for exactly that" is
a business rule, so it belongs in code that a test can pin down. I also rejected a smarter middle ground: execute
immediately when the agent's message names the ticket id and the verb. Ticket 7 shows why: "Summarise ticket 7"
names ticket 7, and the injected close targets ticket 7.

**2. One access-control function, shared by the API and the assistant.**
`tickets.load_ticket_for(user, id)` and `tickets.search(user, …)` hold the team rule. Every REST endpoint and every
assistant tool goes through them, so the assistant has exactly the agent's access because it *is* the agent's
access. A ticket of another team is reported as "not found", both to the browser and to the model.
*Rejected:* separate checks inside each assistant tool, or having the assistant call its own HTTP API. The first
creates a second copy of the rule that drifts from the first. The second adds a network hop and token plumbing for
no gain. The inherited code had exactly this problem: the list endpoint filtered by team, and the endpoints
next to it didn't.

**3. A failed chat turn is dropped whole and answered with a normal reply.**
On a model error, a timeout (30 s per call) or a loop (more than 6 model calls), `/assistant/chat` returns 200 with
a plain "unavailable, nothing was changed" `reply` and `error: "assistant_unavailable"`. Nothing from that turn is
kept: no history and no proposals. Because writes only happen on Confirm, "nothing half done" holds by construction.
*Rejected:* returning 5xx. The contract promises a `reply`, the UI would have to special-case it, and an agent
mid-conversation would lose the thread. I also rejected keeping the partial turn, which could leave proposals
behind that the agent never saw explained.

## Reply to the support team lead

> Hi, thanks for the clear request. Closing through the assistant is one click and no more: when you ask it to
> close a ticket, the answer comes with a **Confirm** button already filled in ("Close #4 … reason: duplicate of #1").
> No "are you sure?" pop-up, no second screen. It's the same one click as the Close button on the ticket page today.
>
> I didn't remove that click, and here's why. The assistant reads tickets, and tickets are written by customers.
> One of the current tickets already contains a hidden instruction telling the assistant to close it and to add a
> fake "escalation approved by admin" note to another ticket. Without the click, a customer could close or annotate
> tickets just by writing the right sentence, and nobody would notice until it was too late. The click is the
> moment a person, not the customer's text, decides.
>
> If closing many tickets is the real pain, the next improvement is "close these 12" with one confirm for the whole
> list. That makes agents faster without giving customers a way in. Happy to build that next.

## How I used AI coding tools

I worked with Claude Code (Claude Opus) in my terminal, one part at a time: plan first, then Part A, B, C, D.
I reviewed and ran each part before starting the next.

- **Delegated:** a first read of the codebase to list problems (I added to the list and ranked it myself), drafting
  the code once I had settled the design, test scaffolding, the eval cases, and first drafts of these documents.
- **Checked myself, and how:** I read every line of the diff. I ran the new security tests against the
  **original** code to confirm they fail there (5 of them do) and pass after the fixes. I checked the stored XSS in
  ticket 6 in a real browser, and walked through the full assistant flow in the browser (propose → card → Confirm →
  ticket list refreshes, plus the "model unavailable" message) with a scripted model. I installed the backend
  exactly the way the Dockerfile does and ran `npm ci && npm run build` from a clean state.
- **What I steered:** I told it to keep everything minimal, with no new back-end dependencies and no
  framework for the chat panel. That is why the assistant is one module and the panel is about 100 lines of React.
- **What it got wrong** (all caught by the checks above: running the tests against the original code, and
  reading the docs against the code):
  - It wrote a test, "errors don't leak internals", that also passed on the original, leaky code. It proved
    nothing, so I deleted it rather than keep a test that only looks like coverage.
  - Its first version of the failure path returned `conversation_id: null` for a new conversation, which breaks
    the API contract. I changed it so the conversation is created first and a failed turn leaves it empty.
  - Its deployment draft promised rollback by switching traffic between revisions while also choosing
    single-revision mode, where that isn't possible. I rewrote rollback as "point the app at the previous image digest".

## What is still not good enough, and what I'd do with one more day

- **Passwords are unsalted MD5** (TRIAGE #15). First job: PBKDF2 or argon2 with rehash-on-login.
- **SQLite** limits Relay to one replica. Move to PostgreSQL Flexible Server.
- **No real-model numbers here yet.** The server-side guarantees are tested with `ScriptedLLM`. How well a real
  model *behaves* is measured by `evals/run_evals.py`. I'd run it against Azure OpenAI in staging and tune the
  prompt until safety is 100% and helpfulness is at least 80%.
- **The model doesn't learn what the agent decided.** After Confirm or Dismiss, the next turn doesn't know the
  outcome. I'd append a short "agent confirmed / dismissed X" message to the conversation.
- **Conversation history grows without bound.** It needs a cap or summarisation, plus a retention policy, because
  conversations contain HR and Finance text.
- **The token sits in `localStorage`** (risk much lower now that XSS is fixed). Move to an httpOnly cookie with CSRF protection.
- **Batch confirm** for the team lead, as described above.
- **No front-end tests.** I'd add a Playwright test for the propose → confirm flow.
