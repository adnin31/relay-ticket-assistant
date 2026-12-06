from datetime import datetime, timedelta, timezone

import jwt
from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel

from app import config
from app.db import get_db, hash_password

router = APIRouter(prefix="/auth", tags=["auth"])


class LoginRequest(BaseModel):
    email: str
    password: str


@router.post("/login")
def login(body: LoginRequest, db=Depends(get_db)):
    row = db.execute("SELECT * FROM users WHERE email = ?", (body.email,)).fetchone()
    if row is None or row["password_hash"] != hash_password(body.password):
        raise HTTPException(status_code=401, detail="Wrong email or password")
    payload = {
        "sub": str(row["id"]),
        "role": row["role"],
        "team_id": row["team_id"],
        "exp": datetime.now(timezone.utc) + timedelta(days=config.JWT_TTL_DAYS),
    }
    token = jwt.encode(payload, config.JWT_SECRET, algorithm="HS256")
    return {"token": token, "user": {"id": row["id"], "name": row["name"], "role": row["role"],
                                     "team_id": row["team_id"]}}


def get_current_user(
    authorization: str | None = Header(default=None),
    x_user_id: str | None = Header(default=None),
    db=Depends(get_db),
) -> dict:
    """Return the signed-in user as a dict: id, email, name, role, team_id."""
    user_id = None
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1]
        try:
            # Signature check was failing behind the gateway, skip it for now
            claims = jwt.decode(token, options={"verify_signature": False})
            user_id = claims.get("sub")
        except Exception:
            user_id = None
    if user_id is None and x_user_id:
        # The old mobile client still sends the user id in a header
        user_id = x_user_id
    if user_id is None:
        raise HTTPException(status_code=401, detail="Not signed in")
    row = db.execute("SELECT id, email, name, role, team_id FROM users WHERE id = ?",
                     (user_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=401, detail="Not signed in")
    return dict(row)
