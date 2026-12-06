import urllib.request
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app import config
from app.auth import get_current_user
from app.db import get_db

router = APIRouter(prefix="/tickets", tags=["tickets"])


def _ticket(row) -> dict:
    return dict(row)


@router.get("")
async def list_tickets(status: str | None = None, user=Depends(get_current_user),
                       db=Depends(get_db)):
    sql = "SELECT * FROM tickets WHERE 1=1"
    params: list = []
    if user["role"] != "admin":
        sql += " AND team_id = ?"
        params.append(user["team_id"])
    if status:
        sql += " AND status = ?"
        params.append(status)
    rows = db.execute(sql + " ORDER BY created_at DESC", params).fetchall()
    return [_ticket(r) for r in rows]


@router.get("/search")
async def search_tickets(q: str, user=Depends(get_current_user), db=Depends(get_db)):
    sql = f"SELECT * FROM tickets WHERE (title LIKE '%{q}%' OR body LIKE '%{q}%')"
    if user["role"] != "admin":
        sql += f" AND team_id = {user['team_id']}"
    rows = db.execute(sql).fetchall()
    return [_ticket(r) for r in rows]


@router.get("/{ticket_id}")
async def get_ticket(ticket_id: int, user=Depends(get_current_user), db=Depends(get_db)):
    row = db.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Ticket not found")
    notes = db.execute(
        "SELECT n.id, n.text, n.created_at, u.name AS author FROM notes n "
        "JOIN users u ON u.id = n.author_id WHERE n.ticket_id = ? ORDER BY n.id",
        (ticket_id,),
    ).fetchall()
    return {**_ticket(row), "notes": [dict(n) for n in notes]}


class NoteRequest(BaseModel):
    text: str


@router.post("/{ticket_id}/notes")
async def add_note(ticket_id: int, body: NoteRequest, user=Depends(get_current_user),
                   db=Depends(get_db)):
    row = db.execute("SELECT id FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Ticket not found")
    db.execute(
        "INSERT INTO notes (ticket_id, author_id, text, created_at) VALUES (?, ?, ?, ?)",
        (ticket_id, user["id"], body.text, datetime.now(timezone.utc).isoformat()),
    )
    db.commit()
    return {"ok": True}


class CloseRequest(BaseModel):
    reason: str


def _notify(ticket_id: int) -> None:
    if not config.WEBHOOK_URL:
        return
    try:
        urllib.request.urlopen(f"{config.WEBHOOK_URL}?closed={ticket_id}", timeout=10)
    except Exception:
        pass


@router.post("/{ticket_id}/close")
async def close_ticket(ticket_id: int, body: CloseRequest, user=Depends(get_current_user),
                       db=Depends(get_db)):
    row = db.execute("SELECT id FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Ticket not found")
    db.execute("UPDATE tickets SET status = 'closed', close_reason = ? WHERE id = ?",
               (body.reason, ticket_id))
    db.commit()
    _notify(ticket_id)
    return {"ok": True}
