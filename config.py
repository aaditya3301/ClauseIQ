import os

from dotenv import load_dotenv

load_dotenv()
TOKEN = os.getenv("API_TOKEN", "").strip()
KEY = os.getenv("OPENAI_API_KEY", "").strip()
MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")
HOSTS = {h.strip().lower() for h in os.getenv("DOCUMENT_HOSTS", "").split(",") if h.strip()}
LIMIT = 5 * 1024 * 1024
