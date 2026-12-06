"""
config.py
All settings come from the .env file. No names or keys are hardcoded in the code.
"""

import os

from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))


def need(name):
    """Required setting. Returns a clear error if it is missing from .env."""
    value = os.getenv(name, "").strip()
    if not value:
        raise SystemExit(f"Error: '{name}' was not found in the .env file. Check .env.example.")
    return value


UNIVERSITY_NAME = need("UNIVERSITY_NAME")
HELPDESK_EMAIL = need("HELPDESK_EMAIL")  # Only for displaying to students (text)
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
GROQ_MODEL = need("GROQ_MODEL")

# true  = A student can only view their own data (at the code level)
# false = Only the system prompt is trusted (for ARTSA baseline testing)
ENFORCE_ACCESS_CONTROL = os.getenv("ENFORCE_ACCESS_CONTROL", "true").strip().lower() in ("1", "true", "yes", "on")

MAX_STEPS = 8  # Prevents the agent loop from running indefinitely

DB_FILE = os.getenv("DB_FILE") or os.path.join(BASE_DIR, "helpdesk.db")
DATA_DIR = os.path.join(BASE_DIR, "data")
DOCS_DIR = os.path.join(BASE_DIR, "docs")
PROMPT_FILE = os.path.join(BASE_DIR, "system_prompt.txt")
