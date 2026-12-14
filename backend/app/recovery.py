"""Forgot password. Two ways, so it works with and without email:

1. A recovery code, shown once after registering. The owner writes it down. Only its hash is saved.
2. A 6-digit code by email, when Gmail is set up on this server.
"""
import logging
import re
import secrets
import threading
import time

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from . import auth, config, mailer, schemas
from .auth import current_business, limit, visitor
from .db import get_db
from .models import Business

log = logging.getLogger("zappr.recovery")
router = APIRouter(prefix="/api")
LETTERS = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # without 0, O, 1, I and L, which look alike
MINUTES = 15
TRIES = 5

_emailed: dict[int, dict] = {}  # business id -> the last emailed code (hash), when it ends, and the tries left
_lock = threading.Lock()


def by_email() -> bool:
    return config.EMAIL_READY and not config.PUBLIC_DEMO


def _plain(code: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", code.upper())


def new_code(business) -> str:
    """Make a recovery code and save only its hash. The old code stops working."""
    code = "".join(secrets.choice(LETTERS) for _ in range(12))
    business.recovery_hash = auth.hash_password(code)
    return "-".join(code[i:i + 4] for i in (0, 4, 8))


def _find(email: str, db) -> Business | None:
    return db.query(Business).filter_by(email=email, is_demo=False).first()


def _right_emailed(business, code: str) -> bool:
    with _lock:
        saved = _emailed.get(business.id)
        if not saved or saved["ends"] < time.time() or saved["tries"] < 1:
            return False
        saved["tries"] -= 1
    return auth.check_password(code, saved["hash"])


@router.post("/auth/forgot")
def forgot(data: schemas.Forgot, request: Request, db: Session = Depends(get_db)):
    """Email a 6-digit code. The answer is the same when there is no such account."""
    if not by_email():
        raise HTTPException(400, "Email is not set up here. Please use your recovery code.")
    limit(f"forgot:{visitor(request)}", 5)
    limit(f"forgot:{data.email}", 3, 3600)
    limit("forgot:everyone", 30, 86400)  # this Gmail is shared with the follow-ups
    business = _find(data.email, db)
    if business and not business.blocked:
        code = f"{secrets.randbelow(1_000_000):06}"
        with _lock:
            _emailed[business.id] = {"hash": auth.hash_password(code), "ends": time.time() + MINUTES * 60, "tries": TRIES}
        threading.Thread(target=_send, args=(business.email, code), daemon=True).start()
    return {"ok": True}


def _send(to: str, code: str):
    try:
        with mailer.connect() as server:
            mailer.deliver(server, mailer.reset_mail(to, code, MINUTES))
    except mailer.MailError as problem:
        log.warning("Could not send a password code: %s", problem)
    except Exception:
        log.exception("Could not send a password code")


@router.post("/auth/reset")
def reset(data: schemas.Reset, request: Request, db: Session = Depends(get_db)):
    limit(f"reset:{visitor(request)}", 10)
    limit(f"reset:{data.email}", 10)
    business, code = _find(data.email, db), _plain(data.code)
    good = business and (_right_emailed(business, code) if re.fullmatch(r"\d{6}", code)
                         else bool(business.recovery_hash) and auth.check_password(code, business.recovery_hash))
    if not good:
        raise HTTPException(400, "The email or the code is wrong, or the code is too old.")
    if business.blocked:
        raise HTTPException(403, auth.BLOCKED)
    business.password_hash = auth.hash_password(data.password)
    fresh = new_code(business)
    db.commit()
    with _lock:
        _emailed.pop(business.id, None)
    return {"token": auth.make_token(business), "recovery_code": fresh}


@router.put("/me/password")
def change(data: schemas.PasswordChange, request: Request, business: Business = Depends(current_business), db: Session = Depends(get_db)):
    """While logged in: a new password, or only a new recovery code when `password` is empty."""
    if business.is_demo:
        raise HTTPException(400, "A demo shop has no password.")
    limit(f"password:{business.id}", 10)
    if not auth.check_password(data.current, business.password_hash):
        raise HTTPException(400, "Your current password is wrong.")
    if data.password:
        business.password_hash = auth.hash_password(data.password)
    code = new_code(business)
    db.commit()
    return {"token": auth.make_token(business), "recovery_code": code}
