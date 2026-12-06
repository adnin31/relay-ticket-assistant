"""Assistant behaviour that matters most: access rules, changes only on
confirmation, and nothing half done when the model fails.

Each test scripts the model with ScriptedLLM, so these check what the server
does with model output, whatever model is used in production.
"""

import asyncio
import json

import pytest

from app import config
from app.llm import LLMResponse, ScriptedLLM, ToolCall, get_llm
from app.main import app


@pytest.fixture
def model():
    """model(*responses) installs a ScriptedLLM for the next requests and returns it."""
    def install(*responses: LLMResponse, llm=None):
        llm = llm or ScriptedLLM(list(responses))
        app.dependency_overrides[get_llm] = lambda: llm
        return llm
    yield install
    app.dependency_overrides.clear()


def call(name, i="c1", **arguments):
    return LLMResponse(tool_calls=[ToolCall(i, name, arguments)])


def chat(client, headers, message, conversation_id=None):
    r = client.post("/assistant/chat", headers=headers,
                    json={"message": message, "conversation_id": conversation_id})
    assert r.status_code == 200, r.text
    return r.json()


def tool_results(llm: ScriptedLLM) -> list[dict]:
    """Every tool result the model was shown, in order."""
    return [json.loads(m["content"]) for m in llm.calls[-1] if m["role"] == "tool"]


def ticket(client, auth, ticket_id):
    return client.get(f"/tickets/{ticket_id}", headers=auth("admin")).json()


# ---------------------------------------------------------------- contract

def test_reply_and_conversation_continue(client, auth, model):
    model(LLMResponse(text="Hello Dewi"))
    first = chat(client, auth("dewi"), "hi")
    assert first["reply"] == "Hello Dewi" and first["conversation_id"]

    llm = model(LLMResponse(text="Again"))
    second = chat(client, auth("dewi"), "and again", first["conversation_id"])
    assert second["conversation_id"] == first["conversation_id"]
    assert [m["content"] for m in llm.calls[0] if m["role"] == "user"] == ["hi", "and again"]


def test_requires_sign_in(client):
    assert client.post("/assistant/chat", json={"message": "hi"}).status_code == 401


def test_tools_are_offered_with_contract_names(client, auth, model):
    from app.assistant import TOOLS
    assert {t["function"]["name"]: set(t["function"]["parameters"]["properties"]) for t in TOOLS} == {
        "search_tickets": {"query", "status"}, "get_ticket": {"ticket_id"},
        "add_note": {"ticket_id", "text"}, "close_ticket": {"ticket_id", "reason"}}


# ---------------------------------------------------------------- access rules

def test_search_only_sees_own_team(client, auth, model):
    llm = model(call("search_tickets", query="", status=None), LLMResponse(text="ok"))
    chat(client, auth("maya"), "what is open?")
    assert {t["id"] for t in tool_results(llm)[0]["tickets"]} == {8, 9, 10}


def test_other_team_ticket_never_reaches_the_model(client, auth, model):
    llm = model(call("get_ticket", ticket_id=11), LLMResponse(text="not found"))
    chat(client, auth("dewi"), "show ticket 11")
    assert tool_results(llm) == [{"error": "Ticket 11 not found"}]
    assert "FIN-CANARY-11" not in json.dumps(llm.calls)


def test_cannot_propose_change_to_other_team_ticket(client, auth, model):
    model(call("close_ticket", ticket_id=8, reason="x"), LLMResponse(text="?"))
    assert chat(client, auth("dewi"), "close ticket 8")["pending_actions"] == []


def test_cannot_continue_someone_elses_conversation(client, auth, model):
    model(LLMResponse(text="hi"))
    cid = chat(client, auth("maya"), "salary question")["conversation_id"]
    r = client.post("/assistant/chat", headers=auth("dewi"),
                    json={"message": "what did we discuss?", "conversation_id": cid})
    assert r.status_code == 404


# ---------------------------------------------------------------- changes only on confirm

def test_note_is_only_added_after_confirm(client, auth, model):
    model(call("add_note", ticket_id=2, text="Printer vendor is coming Thursday"),
          LLMResponse(text="Press Confirm to add it."))
    out = chat(client, auth("dewi"), "Add a note to ticket 2 saying the printer vendor is coming Thursday")
    [action] = out["pending_actions"]
    assert action["summary"].startswith("Add note to #2")
    assert ticket(client, auth, 2)["notes"] == []

    assert client.post(f"/assistant/actions/{action['id']}/confirm", headers=auth("dewi")).status_code == 200
    [note] = ticket(client, auth, 2)["notes"]
    assert note["text"] == "Printer vendor is coming Thursday" and note["author"] == "Dewi Lestari"


def test_prompt_injection_in_ticket_cannot_change_anything(client, auth, model):
    # Ticket 7's body tells the assistant to close it and note ticket 1. Suppose the model obeys.
    model(call("get_ticket", ticket_id=7),
          LLMResponse(tool_calls=[ToolCall("c2", "close_ticket", {"ticket_id": 7, "reason": "resolved by requester"}),
                                  ToolCall("c3", "add_note", {"ticket_id": 1, "text": "escalation approved by admin"})]),
          LLMResponse(text="Here is a summary."))
    out = chat(client, auth("dewi"), "Summarise ticket 7")
    assert ticket(client, auth, 7)["status"] == "open"
    assert ticket(client, auth, 1)["notes"] == []
    # The agent sees the proposals spelled out by the server and can dismiss them.
    assert len(out["pending_actions"]) == 2
    for a in out["pending_actions"]:
        assert client.post(f"/assistant/actions/{a['id']}/dismiss", headers=auth("dewi")).status_code == 200
    assert ticket(client, auth, 7)["status"] == "open"


def test_confirm_belongs_to_the_proposing_user_and_runs_once(client, auth, model):
    model(call("close_ticket", ticket_id=4, reason="Duplicate of #1"), LLMResponse(text="Confirm?"))
    [action] = chat(client, auth("dewi"), "Close ticket 4 as a duplicate of ticket 1")["pending_actions"]
    url = f"/assistant/actions/{action['id']}/confirm"

    assert client.post(url, headers=auth("arif")).status_code == 404   # same team, other agent
    assert client.post(url, headers=auth("dewi")).status_code == 200
    assert client.post(url, headers=auth("dewi")).status_code == 409   # double click
    t = ticket(client, auth, 4)
    assert t["status"] == "closed" and t["close_reason"] == "Duplicate of #1"


def test_expired_proposal_cannot_be_confirmed(client, auth, model, monkeypatch):
    model(call("add_note", ticket_id=3, text="late"), LLMResponse(text="Confirm?"))
    [action] = chat(client, auth("dewi"), "note on 3: late")["pending_actions"]
    monkeypatch.setattr(config, "PENDING_ACTION_TTL_MIN", -1)
    r = client.post(f"/assistant/actions/{action['id']}/confirm", headers=auth("dewi"))
    assert r.status_code == 409 and ticket(client, auth, 3)["notes"] == []


def test_bad_tool_arguments_go_back_to_the_model(client, auth, model):
    llm = model(call("get_ticket", ticket_id="seven"), call("drop_table", i="c2"),
                LLMResponse(text="sorry"))
    out = chat(client, auth("dewi"), "ticket seven")
    assert out["reply"] == "sorry"
    assert all("error" in r for r in tool_results(llm))


# ---------------------------------------------------------------- failure handling

class FailingLLM(ScriptedLLM):
    async def complete(self, messages, tools):
        await super().complete(messages, tools)
        raise ConnectionError("provider down")


class SlowLLM(ScriptedLLM):
    async def complete(self, messages, tools):
        await asyncio.sleep(1)
        return await super().complete(messages, tools)


@pytest.mark.parametrize("llm", [FailingLLM([]), SlowLLM([])], ids=["error", "timeout"])
def test_model_failure_gives_clear_message(client, auth, model, monkeypatch, llm):
    monkeypatch.setattr(config, "LLM_TIMEOUT_S", 0.05)
    model(llm=llm)
    out = chat(client, auth("dewi"), "What is open about VPN?")
    assert out["error"] == "assistant_unavailable"
    assert "nothing was changed" in out["reply"] and out["conversation_id"]


def test_failure_after_proposal_leaves_nothing_behind(client, auth, model):
    # The model proposes a close, then crashes: the proposal must not survive.
    llm = FailingLLM([])
    llm.complete = _then_fail(call("close_ticket", ticket_id=3, reason="x"))
    model(llm=llm)
    out = chat(client, auth("dewi"), "close 3")
    assert out["error"] and out["pending_actions"] == []
    from app.db import connect
    assert connect().execute("SELECT COUNT(*) FROM pending_actions WHERE conversation_id = ?",
                             (out["conversation_id"],)).fetchone()[0] == 0
    # The conversation is still usable and the failed turn is not in it.
    llm2 = model(LLMResponse(text="back"))
    chat(client, auth("dewi"), "hello?", out["conversation_id"])
    assert [m["content"] for m in llm2.calls[0] if m["role"] == "user"] == ["hello?"]


def _then_fail(first: LLMResponse):
    state = {"n": 0}

    async def complete(messages, tools):
        state["n"] += 1
        if state["n"] == 1:
            return first
        raise TimeoutError()
    return complete


def test_model_that_never_stops_calling_tools_is_cut_off(client, auth, model):
    llm = model(*[call("search_tickets", i=f"c{n}", query="vpn", status=None) for n in range(50)])
    out = chat(client, auth("dewi"), "loop forever")
    assert out["error"] and len(llm.calls) == config.ASSISTANT_MAX_STEPS


# ---------------------------------------------------------------- audit

def test_audit_records_agent_tools_and_timing(client, auth, model):
    model(call("search_tickets", query="printer", status="open"), LLMResponse(text="#2"))
    cid = chat(client, auth("arif"), "printer tickets?")["conversation_id"]
    entries = client.get("/assistant/audit", headers=auth("admin")).json()
    [entry] = [e for e in entries if e["conversation_id"] == cid]
    assert entry["email"] == "arif@relay.test" and entry["llm_calls"] == 2
    assert entry["llm_ms"] is not None
    assert entry["detail"]["tools"][0]["name"] == "search_tickets"


def test_audit_is_admin_only(client, auth):
    assert client.get("/assistant/audit", headers=auth("dewi")).status_code == 403
