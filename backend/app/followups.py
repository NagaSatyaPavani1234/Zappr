"""One click writes a message for every customer who is due. The owner checks and sends each one."""
import logging
import threading

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session, selectinload

from . import actions, ai, config, leads, schemas, scoring
from .auth import current_business
from .db import SessionLocal, get_db
from .models import Business, Draft, Lead

log = logging.getLogger("zappr.followups")
router = APIRouter(prefix="/api")
BATCH = 8  # customers in one Gemini request, so 50 customers need only 7 requests

_jobs: dict[int, dict] = {}  # business id -> progress of the last "write all"
_lock = threading.Lock()


def _due_soon(db, business) -> list[Lead]:
    """Open enquiries whose follow-up date is past, today or tomorrow."""
    found = db.query(Lead).options(selectinload(Lead.draft)).filter(Lead.business_id == business.id, Lead.status.not_in(config.CLOSED),
                                  Lead.reason != "Not interested")
    return [lead for lead in found if scoring.days_to_due(lead) <= 1]


def save_draft(lead, text, language, engine, basis):
    if lead.draft is None:
        lead.draft = Draft()
    lead.draft.text, lead.draft.language, lead.draft.engine = text, language, engine
    lead.draft.basis, lead.draft.edited, lead.draft.written_at = basis, False, config.now()


def show_draft(lead, business, action) -> dict | None:
    """The saved message. An old one is hidden when the customer's details or next step have changed since."""
    draft = lead.draft
    if not draft:
        return None
    changed = draft.basis != ai.template(lead, business, action, draft.language)
    if changed and not draft.edited:
        return None
    return {"text": draft.text, "language": draft.language, "engine": draft.engine, "edited": draft.edited,
            "changed": changed, "written_at": draft.written_at}


@router.get("/followups")
def list_followups(business: Business = Depends(current_business), db: Session = Depends(get_db)):
    due = {lead.id: lead for lead in _due_soon(db, business)}
    items = leads.analyse(list(due.values()), business, leads.products_of(db, business))
    for item in items:
        lead = due[item["id"]]
        item["days_to_due"] = scoring.days_to_due(lead)
        item["draft"] = show_draft(lead, business, item["action"])
    items.sort(key=lambda i: (i["days_to_due"] > 0, -i["recovery"]["score"], -i["id"]))
    return {"items": items, "job": _jobs.get(business.id)}


@router.post("/followups/write", status_code=202)
def write_all(data: schemas.WriteAllIn, business: Business = Depends(current_business), db: Session = Depends(get_db)):
    """Start writing in the background. Messages the owner changed by hand are kept."""
    with _lock:
        job = _jobs.get(business.id)
        if job and job["running"]:
            return job
        ids = [lead.id for lead in _due_soon(db, business) if not (lead.draft and lead.draft.edited)]
        job = _jobs[business.id] = {"running": bool(ids), "total": len(ids), "done": 0, "templates": 0}
    if ids:
        threading.Thread(target=_write, args=(business.id, ids, data.language, job), daemon=True).start()
    return job


def _write(business_id: int, ids: list[int], language: str, job: dict):
    try:
        for start in range(0, len(ids), BATCH):
            _write_batch(business_id, ids[start:start + BATCH], language, job)
            job["done"] = min(len(ids), start + BATCH)
    except Exception:
        log.exception("Writing follow-ups stopped")
    finally:
        job["running"] = False


def _write_batch(business_id, ids, language, job):
    with SessionLocal() as db:
        business = db.get(Business, business_id)
        products = leads.products_of(db, business)
        tasks = []
        for lead in db.query(Lead).filter(Lead.id.in_(ids), Lead.business_id == business_id):
            action = actions.recommend(lead, products, business)
            tasks.append(ai.prepare(lead, business, action, language or lead.language) | {"id": lead.id})
    results = ai.write_many(tasks)  # slow, so the database is closed while we wait

    with SessionLocal() as db:
        for task in tasks:
            lead = db.get(Lead, task["id"])
            # Skip anyone the owner deleted, closed, messaged or edited while we were writing.
            if not lead or lead.status in config.CLOSED or scoring.days_to_due(lead) > 1 or (lead.draft and lead.draft.edited):
                continue
            message, engine = results[task["id"]]
            save_draft(lead, message, task["language"], engine, task["draft"])
            job["templates"] += engine == "template"
        db.commit()


@router.put("/leads/{lead_id}/draft")
def edit_draft(lead_id: int, data: schemas.DraftIn,
               business: Business = Depends(current_business), db: Session = Depends(get_db)):
    """Keep the owner's own changes to a message."""
    lead = leads.find_lead(lead_id, business, db)
    if lead.draft and lead.draft.text != data.text:
        lead.draft.text, lead.draft.edited = data.text, True
        db.commit()
    return {"ok": True}
