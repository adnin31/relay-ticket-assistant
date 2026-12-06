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
        "exp": datetime.now(timezone.utc) + timedelta(hours=config.JWT_TTL_HOURS),
    }
    token = jwt.encode(payload, config.JWT_SECRET, algorithm="HS256")
    return {"token": token, "user": {"id": row["id"], "name": row["name"], "role": row["role"],
                                     "team_id": row["team_id"]}}


def get_current_user(authorization: str | None = Header(default=None), db=Depends(get_db)) -> dict:
    """Return the signed-in user as a dict: id, email, name, role, team_id.

    Role and team are read from the database, not the token, so a role change
    takes effect on the next request.
    """
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Not signed in")
    try:
        claims = jwt.decode(authorization.split(" ", 1)[1], config.JWT_SECRET,
                            algorithms=["HS256"], options={"require": ["sub", "exp"]})
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Not signed in")
    row = db.execute("SELECT id, email, name, role, team_id FROM users WHERE id = ?",
                     (claims["sub"],)).fetchone()
    if row is None:
        raise HTTPException(status_code=401, detail="Not signed in")
    return dict(row)
