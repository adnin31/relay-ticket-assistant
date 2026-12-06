import os
import secrets

# Everything secret comes from the environment. Without JWT_SECRET we generate a
# random one per process: fine for local dev and tests (tokens die on restart),
# never a shared default that can be read from the source.
JWT_SECRET = os.getenv("JWT_SECRET") or secrets.token_urlsafe(32)
JWT_TTL_HOURS = int(os.getenv("JWT_TTL_HOURS", "8"))
DB_PATH = os.getenv("RELAY_DB_PATH", "relay.db")
WEBHOOK_URL = os.getenv("WEBHOOK_URL", "")
CORS_ORIGINS = [o for o in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",") if o]

LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1")
LLM_MODEL = os.getenv("LLM_MODEL", "gpt-4o-mini")
LLM_TIMEOUT_S = float(os.getenv("LLM_TIMEOUT_S", "30"))
ASSISTANT_MAX_STEPS = 6          # model calls per chat message
PENDING_ACTION_TTL_MIN = 15      # a proposed change must be confirmed within this
