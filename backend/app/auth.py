"""Simple JWT login."""
import hashlib
import hmac
import secrets
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from . import config
from .db import get_db
from .models import Business

bearer = HTTPBearer(auto_error=False)
BLOCKED = "This business is blocked. Please contact the Zappr admin."
_hits = defaultdict(deque)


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


def make_token(business: Business) -> str:
    expires = datetime.now(timezone.utc) + timedelta(days=3)
    return jwt.encode({"sub": str(business.id), "exp": expires}, config.JWT_SECRET, algorithm="HS256")


def current_business(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)
) -> Business:
    try:
        data = jwt.decode(credentials.credentials, config.JWT_SECRET, algorithms=["HS256"])
        business = db.get(Business, int(data["sub"]))
    except (AttributeError, jwt.PyJWTError, KeyError, ValueError):
        business = None
    if not business:
        raise HTTPException(401, "Please log in again.")
    if business.blocked:
        raise HTTPException(401, BLOCKED)
    return business
