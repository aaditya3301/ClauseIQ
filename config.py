import os

from dotenv import load_dotenv

load_dotenv()
TOKEN = os.getenv("API_TOKEN", "").strip()
KEY = os.getenv("GEMINI_API_KEY", "").strip()
MODEL = os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite")
HOSTS = {h.strip().lower() for h in os.getenv("DOCUMENT_HOSTS", "").split(",") if h.strip()}
LIMIT = 5 * 1024 * 1024
PROVIDER = os.getenv("GEMINI_PROVIDER", "vertex").strip().lower()
