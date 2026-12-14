"""Simple JWT login."""
import hashlib
import hmac
import secrets
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from . import config
from .db import get_db
from .models import Business

bearer = HTTPBearer(auto_error=False)
BLOCKED = "This business is blocked. Please contact the Zappr admin."
_hits = defaultdict(deque)


def visitor(request: Request) -> str:
    """The visitor's address, used only to count tries. Online, the host passes it on in a header."""
    passed_on = request.headers.get("cf-connecting-ip") or request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    return passed_on[:60] or (request.client.host if request.client else "")


def limit(key: str, most: int, seconds: int = 600):
    """Stop someone from sending too many requests."""
    now, hits = time.time(), _hits[key]
    while hits and hits[0] < now - seconds:
        hits.popleft()
    if len(hits) >= most:
        raise HTTPException(429, "Too many tries. Please wait a few minutes.")
    hits.append(now)


def hash_password(password: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 310_000).hex()
    return f"{salt}${digest}"


def check_password(password: str, stored: str) -> bool:
    salt = stored.split("$")[0]
    return hmac.compare_digest(hash_password(password, salt), stored)


def _password_mark(business: Business) -> str:
    """Changes with the password, so a new password also logs out every other device."""
    return hashlib.sha256(business.password_hash.encode()).hexdigest()[:16]


def make_token(business: Business) -> str:
    expires = datetime.now(timezone.utc) + timedelta(days=3)
    return jwt.encode({"sub": str(business.id), "shop": business.slug, "pass": _password_mark(business), "exp": expires}, config.JWT_SECRET, algorithm="HS256")


def current_business(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)
) -> Business:
    try:
        data = jwt.decode(credentials.credentials, config.JWT_SECRET, algorithms=["HS256"])
        business = db.get(Business, int(data["sub"]))
        if business and data.get("shop", business.slug) != business.slug:
            business = None  # the database was reset, and this number now belongs to another shop
        if business and data.get("pass", _password_mark(business)) != _password_mark(business):
            business = None  # the password was changed
    except (AttributeError, jwt.PyJWTError, KeyError, ValueError):
        business = None
    if not business:
        raise HTTPException(401, "Please log in again.")
    if business.blocked:
        raise HTTPException(401, BLOCKED)
    return business
