"""The Zappr admin: runs the platform, sees counts only, and can block a business.

No customer name, phone number, email or message ever leaves this file.
"""
import hashlib
import hmac
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import case, func
from sqlalchemy.orm import Session

from . import ai, config, mailer, schemas
from .auth import bearer, limit, visitor
from .db import get_db
from .models import Activity, Business, Lead, Usage

router = APIRouter(prefix="/api/admin")


def _allowed(request: Request) -> bool:
    """Only this computer, or a real website with https, so the password never crosses the Wi-Fi as plain text."""
    return mailer.here(request) or config.PUBLIC_URL.startswith("https://")


def _fingerprint() -> str:
    """Changes with the admin login, so old admin tokens stop working."""
    return hashlib.sha256(f"{config.ADMIN_EMAIL}\n{config.ADMIN_PASSWORD}\n{config.JWT_SECRET}".encode()).hexdigest()[:24]


def current_admin(request: Request, credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
    try:
        data = jwt.decode(credentials.credentials, config.JWT_SECRET, algorithms=["HS256"])
        good = data.get("role") == "admin" and hmac.compare_digest(str(data.get("key")), _fingerprint())
    except (AttributeError, jwt.PyJWTError):
        good = False
    if not (good and config.ADMIN_READY and _allowed(request)):
        raise HTTPException(401, "Please log in as the Zappr admin.")


@router.get("/status")
def status(request: Request):
    return {"ready": config.ADMIN_READY, "allowed": _allowed(request)}


@router.post("/login")
def login(data: schemas.Login, request: Request):
    limit(f"admin:{visitor(request)}", 10)
    limit("admin:everyone", 50)  # also stops guessing from many addresses
    if not _allowed(request):
        raise HTTPException(403, "The admin page only opens on the computer that runs Zappr.")
    if not config.ADMIN_READY:
        raise HTTPException(400, "The admin login is not set up yet.")
    right_email = hmac.compare_digest(data.email.strip().lower().encode(), config.ADMIN_EMAIL.encode())
    right_password = hmac.compare_digest(data.password.encode(), config.ADMIN_PASSWORD.encode())
    if not (right_email and right_password):
        raise HTTPException(400, "The email or password is wrong.")
    expires = datetime.now(timezone.utc) + timedelta(hours=12)
    return {"token": jwt.encode({"sub": "admin", "role": "admin", "key": _fingerprint(), "exp": expires},
                                config.JWT_SECRET, algorithm="HS256")}


@router.get("/overview", dependencies=[Depends(current_admin)])
def overview(request: Request, db: Session = Depends(get_db)):
    counts = {row.business_id: row for row in db.query(
        Lead.business_id, func.count().label("enquiries"),
        func.sum(case((Lead.is_sample, 1), else_=0)).label("samples"),
        func.sum(Lead.follow_up_count).label("follow_ups"),
        func.sum(case((Lead.recovered, 1), else_=0)).label("recovered"),
    ).group_by(Lead.business_id)}
    shops = []
    for business in db.query(Business).order_by(Business.created_at.desc(), Business.id.desc()):
        row = counts.get(business.id)
        shops.append({"id": business.id, "name": business.name, "category": business.category, "joined": business.created_at,
                      "is_demo": business.is_demo, "blocked": business.blocked,
                      **{key: int(getattr(row, key)) if row else 0 for key in ("enquiries", "samples", "follow_ups", "recovered")}})
    today = config.now().date()
    used = {u.name: u.count for u in db.query(Usage).filter_by(day=today)}
    return {
        "totals": {"registered": sum(not s["is_demo"] for s in shops), "demos": sum(s["is_demo"] for s in shops),
                   "blocked": sum(s["blocked"] for s in shops)}
        | {key: sum(s[key] for s in shops) for key in ("enquiries", "samples", "follow_ups", "recovered")},
        "businesses": shops,
        "gemini": ai.status() | {"answered": used.get("gemini_ok", 0), "failed": used.get("gemini_failed", 0)},
        "email": {"ready": config.EMAIL_READY, "sent": mailer.sent_today(db), "limit": config.EMAIL_DAILY_LIMIT,
                  "all": db.query(Activity).filter(Activity.kind == "email").count()},
    }


@router.put("/businesses/{business_id}", dependencies=[Depends(current_admin)])
def set_blocked(business_id: int, data: schemas.BlockIn, db: Session = Depends(get_db)):
    business = db.get(Business, business_id)
    if not business:
        raise HTTPException(404, "This business was not found.")
    business.blocked = data.blocked
    db.commit()
    return {"id": business.id, "blocked": business.blocked}
