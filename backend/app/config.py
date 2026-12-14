"""All settings come from backend/.env. Nothing secret is written in the code."""
import os
import secrets
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def env(name: str, default: str = "") -> str:
    return (os.getenv(name) or "").strip() or default


GEMINI_API_KEY = env("GEMINI_API_KEY")
GEMINI_MODEL = env("GEMINI_MODEL", "gemini-flash-lite-latest")  # the bigger Flash models were too slow
GEMINI_DAILY_LIMIT = 400  # requests a day on the live website, so strangers cannot use up the key
DATABASE_URL = env("DATABASE_URL", f"sqlite:///{(BASE_DIR / 'zappr.db').as_posix()}")
JWT_SECRET = env("JWT_SECRET") or secrets.token_hex(32)
PUBLIC_URL = env("PUBLIC_URL", env("RENDER_EXTERNAL_URL")).rstrip("/")  # the website address, once Zappr is online (Render fills in its own)
PUBLIC_DEMO = env("PUBLIC_DEMO") == "1"  # the live website: anyone may open a demo shop, and each visitor gets their own copy
GMAIL_ADDRESS = env("GMAIL_ADDRESS")
GMAIL_APP_PASSWORD = "".join(env("GMAIL_APP_PASSWORD").split())  # Google shows it with spaces
EMAIL_READY = bool(GMAIL_ADDRESS and GMAIL_APP_PASSWORD)
EMAIL_DAILY_LIMIT = 100  # Gmail allows about 500 a day
EMAIL_GAP = 3  # seconds between two emails
ADMIN_EMAIL = env("ADMIN_EMAIL").lower()
ADMIN_PASSWORD = env("ADMIN_PASSWORD")
ADMIN_READY = bool(ADMIN_EMAIL) and len(ADMIN_PASSWORD) >= 8
DEMO_LOGIN = env("DEMO_LOGIN", "1") == "1"  # the "Try the demo" button, only on this computer
PORT = int(env("PORT", "8000"))

DATASET = BASE_DIR / "data" / "zappr_leads_v2.csv"
MODEL_FILE = BASE_DIR / "model" / "buy_model.joblib"
FRONTEND_DIST = BASE_DIR.parent / "frontend" / "dist"

CATEGORIES = ["Boutique", "Cosmetics", "Electronics", "Furniture", "Jewellery", "Salon", "Footwear", "Other"]
SOURCES = ["WhatsApp", "Instagram", "Walk-in", "Phone", "Website", "Referral"]
STATUSES = ["New", "Contacted", "Responded", "Pending", "Purchased", "Not interested"]
REASONS = ["High price", "Size unavailable", "Product unavailable", "Delivery concern", "Needs more info",
           "Missed follow-up", "Not interested"]
NO_SIZES = ("Cosmetics", "Electronics", "Furniture", "Salon")  # "Size unavailable" makes no sense for these
LANGUAGES = ["English", "Telugu", "Hindi"]
INTERESTS = ["High", "Medium", "Low"]
CLOSED = ("Purchased", "Not interested")
SLOW_DELIVERY_DAYS = 7  # longer than this can make a customer think again
FOLLOW_UP_DAYS = 3  # a customer is due again this many days after the last follow-up


def reasons_for(category: str) -> list[str]:
    return [r for r in REASONS if r != "Size unavailable" or category not in NO_SIZES]


def now() -> datetime:
    """Indian time, stored without a timezone."""
    return datetime.now(ZoneInfo("Asia/Kolkata")).replace(tzinfo=None, microsecond=0)
