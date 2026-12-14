"""Follow-ups by email, sent from the shop's own Gmail. Only messages the owner checked and confirmed are sent."""
import logging
import smtplib
import ssl
import threading
from datetime import timedelta
from email.message import EmailMessage
from email.utils import formataddr, formatdate, make_msgid

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from . import config, leads, schemas
from .auth import BLOCKED, current_business
from .db import SessionLocal, get_db
from .models import Activity, Business, Lead

log = logging.getLogger("zappr.mailer")
router = APIRouter(prefix="/api/email")

SUBJECT = {"English": "Your enquiry at {shop}", "Telugu": "{shop}: మీ ఎంక్వైరీ గురించి", "Hindi": "{shop}: आपकी पूछताछ के बारे में"}
FOOTER = {"English": "You are getting this email because you asked {shop} about a product. Reply \"stop\" if you do not want more emails.",
          "Telugu": "మీరు {shop} లో ఒక ప్రోడక్ట్ గురించి అడిగారు కాబట్టి ఈ ఈమెయిల్ వచ్చింది. ఇక వద్దు అనుకుంటే \"stop\" అని రిప్లై ఇవ్వండి.",
          "Hindi": "आपने {shop} से एक प्रोडक्ट के बारे में पूछा था, इसलिए यह ईमेल आया है। और ईमेल नहीं चाहिए तो \"stop\" लिखकर रिप्लाई करें।"}

_jobs: dict[int, dict] = {}  # business id -> progress of the last "email all"
_lock = threading.Lock()


class MailError(Exception):
    """Nothing more can be sent now. The text is shown to the owner."""


def here(request: Request) -> bool:
    """Every account on this server shares one Gmail, so only the computer that runs Zappr may send.

    On the live website, or through a tunnel (which adds these headers), nobody counts as being at the computer.
    """
    return (not config.PUBLIC_DEMO and request.client is not None and request.client.host in ("127.0.0.1", "::1")
            and not any(name in request.headers for name in ("x-forwarded-for", "cf-connecting-ip", "forwarded")))


def sent_today(db) -> int:
    since = config.now() - timedelta(hours=24)
    return db.query(Activity).filter(Activity.kind == "email", Activity.at >= since).count()


def reply_address(business) -> str:
    """Where customers' answers go. Blank only for a demo shop without its own address: then they go to the sending Gmail."""
    return business.reply_email or ("" if business.is_demo else business.email)


def status(request, business, db) -> dict:
    allowed = here(request)
    return {"ready": config.EMAIL_READY, "allowed": allowed, "online": config.PUBLIC_DEMO, "address": config.GMAIL_ADDRESS if allowed else "",
            "reply_to": reply_address(business),
            "left": max(0, config.EMAIL_DAILY_LIMIT - sent_today(db)), "job": _jobs.get(business.id)}


def build(shop: str, to: str, text: str, language: str, reply_to: str = "") -> EmailMessage:
    shop = " ".join(shop.split())  # a subject must stay on one line
    mail = EmailMessage()
    mail["From"] = formataddr((shop, config.GMAIL_ADDRESS))
    mail["To"] = to
    if reply_to:  # answers go to the shop that wrote, not to the shared Gmail
        mail["Reply-To"] = reply_to
    mail["Subject"] = SUBJECT.get(language, SUBJECT["English"]).format(shop=shop)
    mail["Date"] = formatdate(localtime=True)
    mail["Message-ID"] = make_msgid(domain="gmail.com")
    mail.set_content(f"{text}\n\n--\n{FOOTER.get(language, FOOTER['English']).format(shop=shop)}\n")
    return mail


def reset_mail(to: str, code: str, minutes: int) -> EmailMessage:
    mail = EmailMessage()
    mail["From"] = formataddr(("Zappr", config.GMAIL_ADDRESS))
    mail["To"] = to
    mail["Subject"] = "Your Zappr code"
    mail["Date"] = formatdate(localtime=True)
    mail["Message-ID"] = make_msgid(domain="gmail.com")
    mail.set_content(f"Your code to set a new Zappr password is {code}\n\nIt works for {minutes} minutes. "
                     "Do not share it with anyone. If you did not ask for it, ignore this email.\n")
    return mail


def connect():
    try:
        server = smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=20, context=ssl.create_default_context())
    except OSError:
        raise MailError("Zappr could not reach Gmail. Check the internet. Some college Wi-Fi networks block email, so try a phone hotspot.") from None
    try:
        server.login(config.GMAIL_ADDRESS, config.GMAIL_APP_PASSWORD)
    except (smtplib.SMTPException, OSError, UnicodeError):  # never log this one, it is about the password
        server.close()
        raise MailError("Gmail did not accept the address or the app password. Check both in backend\\.env and start Zappr again.") from None
    return server


def deliver(server, mail) -> bool:
    """True = Gmail accepted it. False = this one address was refused. MailError = stop sending."""
    try:
        server.send_message(mail)
        return True
    except smtplib.SMTPRecipientsRefused as e:
        code, reason = next(iter(e.recipients.values()))
        if code == 550 and b"5.4.5" in reason:
            raise MailError("Gmail's daily limit is reached. Try again tomorrow.") from None
        return False
    except smtplib.SMTPDataError as e:
        if b"5.4.5" in (e.smtp_error if isinstance(e.smtp_error, bytes) else str(e.smtp_error).encode()):
            raise MailError("Gmail's daily limit is reached. Try again tomorrow.") from None
        raise MailError(f"Gmail stopped accepting emails (code {e.smtp_code}). Try again later.") from None
    except (smtplib.SMTPException, OSError):
        raise MailError("The connection to Gmail was lost. Check the last customer before you send again.") from None


def _check(request):
    if not here(request):
        raise HTTPException(403, "Emails can only be sent from the computer that runs Zappr.")
    if not config.EMAIL_READY:
        raise HTTPException(400, "Email is not set up yet. Add GMAIL_ADDRESS and GMAIL_APP_PASSWORD in backend\\.env and start Zappr again.")


@router.get("")
def get_status(request: Request, business: Business = Depends(current_business), db: Session = Depends(get_db)):
    return status(request, business, db)


@router.post("/test")
def send_test(request: Request, business: Business = Depends(current_business)):
    """One email from the owner's Gmail to the same Gmail, to check the setup."""
    _check(request)
    try:
        with connect() as server:
            if not deliver(server, build(business.name, config.GMAIL_ADDRESS, "Zappr can send emails from this Gmail.", "English")):
                raise MailError("Gmail refused this address. Check GMAIL_ADDRESS in backend\\.env.")
    except MailError as e:
        raise HTTPException(502, str(e)) from None
    return {"ok": True}


@router.post("/send", status_code=202)
def send_all(data: schemas.EmailAllIn, request: Request,
             business: Business = Depends(current_business), db: Session = Depends(get_db)):
    """Send exactly the messages the owner saw and confirmed, in the background."""
    _check(request)
    items = {item.lead_id: item.text for item in data.messages}
    with _lock:
        if any(job["running"] for job in _jobs.values()):
            raise HTTPException(409, "Emails are already being sent. Please wait until they finish.")
        left = config.EMAIL_DAILY_LIMIT - sent_today(db)
        if len(items) > left:
            raise HTTPException(400, f"Zappr sends at most {config.EMAIL_DAILY_LIMIT} emails in 24 hours to keep your Gmail safe. {max(0, left)} are left now.")
        job = _jobs[business.id] = {"running": True, "stop": False, "total": len(items), "sent": 0, "skipped": [], "error": ""}
    threading.Thread(target=_send, args=(business.id, items, job), daemon=True).start()
    return job


@router.post("/stop")
def stop(business: Business = Depends(current_business)):
    if job := _jobs.get(business.id):
        job["stop"] = True
    return job


def _send(business_id: int, items: dict[int, str], job: dict):
    wait = threading.Event()
    try:
        with connect() as server:
            for number, (lead_id, text) in enumerate(items.items()):
                if number:
                    wait.wait(config.EMAIL_GAP)  # slow on purpose, so Gmail does not see it as spam
                if job["stop"]:
                    break
                with SessionLocal() as db:
                    lead = db.get(Lead, lead_id)
                    if not lead or lead.business_id != business_id:
                        continue
                    # Skip anyone who was closed, messaged or lost their email after the owner confirmed.
                    if not lead.email or not lead.draft or lead.status in config.CLOSED:
                        job["skipped"].append(lead.name)
                        continue
                    business = db.get(Business, business_id)
                    if business.blocked:
                        raise MailError(BLOCKED)
                    shop, reply_to = business.name, reply_address(business)
                    to, name, language = lead.email, lead.name, lead.draft.language
                if not deliver(server, build(shop, to, text, language, reply_to)):
                    job["skipped"].append(name)
                    continue
                job["sent"] += 1
                with SessionLocal() as db:
                    if lead := db.get(Lead, lead_id):
                        leads.count_followup(lead, "email", text)
                        db.commit()
    except MailError as e:
        job["error"] = str(e)
    except Exception:
        log.exception("Sending emails stopped")
        job["error"] = "Sending stopped because of a problem. Check the Zappr window."
    finally:
        job["running"] = False
