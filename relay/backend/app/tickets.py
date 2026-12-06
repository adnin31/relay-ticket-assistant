"""Ticket endpoints and the ticket operations behind them.

The plain functions (search, load_ticket_for, add_note, close) hold the
business rules and are shared with the assistant, so access control lives in
one place: an agent only sees and changes their own team's tickets, an admin
sees all. A ticket the user may not see is reported as not found.
"""

import urllib.request
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app import config
from app.auth import get_current_user
from app.db import get_db

router = APIRouter(prefix="/tickets", tags=["tickets"])


class TicketNotFound(Exception):
    pass


def _scope(user: dict) -> tuple[str, list]:
    if user["role"] == "admin":
        return "", []
    return " AND team_id = ?", [user["team_id"]]


def search(db, user: dict, query: str = "", status: str | None = None) -> list[dict]:
    scope_sql, params = _scope(user)
    sql = "SELECT * FROM tickets WHERE 1=1" + scope_sql
    if query:
        like = f"%{query}%"
        sql += " AND (title LIKE ? OR body LIKE ?)"
        params += [like, like]
    if status:
        sql += " AND status = ?"
        params.append(status)
    return [dict(r) for r in db.execute(sql + " ORDER BY created_at DESC", params).fetchall()]


def load_ticket_for(db, user: dict, ticket_id: int) -> dict:
    scope_sql, params = _scope(user)
    row = db.execute("SELECT * FROM tickets WHERE id = ?" + scope_sql,
                     [ticket_id, *params]).fetchone()
    if row is None:
        raise TicketNotFound(ticket_id)
    notes = db.execute(
        "SELECT n.id, n.text, n.created_at, u.name AS author FROM notes n "
        "JOIN users u ON u.id = n.author_id WHERE n.ticket_id = ? ORDER BY n.id",
        (ticket_id,),
    ).fetchall()
    return {**dict(row), "notes": [dict(n) for n in notes]}


def add_note(db, user: dict, ticket_id: int, text: str) -> None:
    load_ticket_for(db, user, ticket_id)
    db.execute(
        "INSERT INTO notes (ticket_id, author_id, text, created_at) VALUES (?, ?, ?, ?)",
        (ticket_id, user["id"], text, datetime.now(timezone.utc).isoformat()),
    )
    db.commit()


def close(db, user: dict, ticket_id: int, reason: str) -> bool:
    """Close the ticket. Returns False if it was already closed."""
    if load_ticket_for(db, user, ticket_id)["status"] == "closed":
        return False
    db.execute("UPDATE tickets SET status = 'closed', close_reason = ? WHERE id = ?",
               (reason, ticket_id))
    db.commit()
    _notify(ticket_id)
    return True


def _notify(ticket_id: int) -> None:
    # Deferred (see TRIAGE.md): blocking call, errors swallowed, no retry.
    if not config.WEBHOOK_URL:
        return
    try:
        urllib.request.urlopen(f"{config.WEBHOOK_URL}?closed={ticket_id}", timeout=10)
    except Exception:
        pass


def _not_found():
    return HTTPException(status_code=404, detail="Ticket not found")


@router.get("")
def list_tickets(status: Literal["open", "closed"] | None = None,
                 user=Depends(get_current_user), db=Depends(get_db)):
    return search(db, user, status=status)


@router.get("/search")
def search_tickets(q: str, user=Depends(get_current_user), db=Depends(get_db)):
    return search(db, user, query=q)


@router.get("/{ticket_id}")
def get_ticket(ticket_id: int, user=Depends(get_current_user), db=Depends(get_db)):
    try:
        return load_ticket_for(db, user, ticket_id)
    except TicketNotFound:
        raise _not_found()


class NoteRequest(BaseModel):
    text: str = Field(min_length=1, max_length=5000)


@router.post("/{ticket_id}/notes")
def post_note(ticket_id: int, body: NoteRequest, user=Depends(get_current_user),
              db=Depends(get_db)):
    try:
        add_note(db, user, ticket_id, body.text)
    except TicketNotFound:
        raise _not_found()
    return {"ok": True}


class CloseRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=500)


@router.post("/{ticket_id}/close")
def close_ticket(ticket_id: int, body: CloseRequest, user=Depends(get_current_user),
                 db=Depends(get_db)):
    try:
        if not close(db, user, ticket_id, body.reason):
            raise HTTPException(status_code=409, detail="Ticket is already closed")
    except TicketNotFound:
        raise _not_found()
    return {"ok": True}
