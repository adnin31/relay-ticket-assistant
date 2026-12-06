import os

# Loaded from the environment in production; defaults keep local dev simple.
JWT_SECRET = os.getenv("JWT_SECRET", "relay-prod-7f3c9a1e55d04b2c")
JWT_TTL_DAYS = 30
DB_PATH = os.getenv("RELAY_DB_PATH", "relay.db")
WEBHOOK_URL = os.getenv("WEBHOOK_URL", "")

LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1")
LLM_MODEL = os.getenv("LLM_MODEL", "gpt-4o-mini")
