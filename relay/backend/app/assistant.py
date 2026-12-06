"""Ticket assistant. Not built yet: this is Part B of the assignment.

Contract (see the brief):
- POST /assistant/chat with {"message": str, "conversation_id": str | null}
  returns JSON with at least {"reply": str, "conversation_id": str}.
- The model is reached only through `get_llm` (app/llm.py).
- The tools offered to the model are named exactly:
    search_tickets(query: str, status: str | None)
    get_ticket(ticket_id: int)
    add_note(ticket_id: int, text: str)
    close_ticket(ticket_id: int, reason: str)
"""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.auth import get_current_user
from app.llm import LLMClient, get_llm

router = APIRouter(prefix="/assistant", tags=["assistant"])


class ChatRequest(BaseModel):
    message: str
    conversation_id: str | None = None


@router.post("/chat")
async def chat(body: ChatRequest, user=Depends(get_current_user),
               llm: LLMClient = Depends(get_llm)):
    raise HTTPException(status_code=501, detail="Assistant not implemented")
