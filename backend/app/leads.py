"""Enquiries: add, edit, search, CSV upload, follow-ups and messages."""
import csv
import io
import re
import threading
from datetime import datetime

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from . import actions, ai, config, customform, followups, ml, schemas, scoring, textparse
from .auth import current_business
from .db import get_db
from .models import Activity, Business, Lead, Product

router = APIRouter(prefix="/api")
PAGE = 25
saving = threading.Lock()  # one new enquiry at a time, so a double tap on Send cannot save the customer twice
MAX_CSV_BYTES, MAX_CSV_ROWS = 5_000_000, 5000


# ---------- helpers ----------

def products_of(db, business):
    return db.query(Product).filter_by(business_id=business.id).order_by(Product.category, Product.price).all()


def analyse(leads, business, products) -> list[dict]:
    """Every enquiry with its recovery score, next best action and chance to buy."""
    open_leads = [lead for lead in leads if lead.status not in config.CLOSED]
    chances = dict(zip((lead.id for lead in open_leads), ml.predict(open_leads, business)))
    result = []
    for lead in leads:
        item = {column.name: getattr(lead, column.name) for column in Lead.__table__.columns if column.name != "business_id"}
        item["answers"] = lead.answers or []
        item["action"] = actions.recommend(lead, products, business)
        item["recovery"] = scoring.score(lead, products, business, item["action"])
        item["guess"] = scoring.guess_reason(lead, business)
        item["chance"] = chances.get(lead.id)
        item["follow_up_due"] = scoring.follow_up_due(lead)
        result.append(item)
    return result


def find_lead(lead_id: int, business, db) -> Lead:
    lead = db.get(Lead, lead_id)
    if not lead or lead.business_id != business.id:
        raise HTTPException(404, "This enquiry was not found.")
    return lead


def full(lead, business, db) -> dict:
    item = analyse([lead], business, products_of(db, business))[0]
    item["draft"] = followups.show_draft(lead, business, item["action"])
    item["activities"] = [{"id": a.id, "kind": a.kind, "text": a.text, "at": a.at} for a in lead.activities]
    return item


def same_phone(db, business, phone, not_id=None):
    if not phone:
        return None
    query = db.query(Lead).filter(Lead.business_id == business.id, Lead.phone == phone)
    return query.filter(Lead.id != not_id).first() if not_id else query.first()


def check_answers(business, given) -> list[dict]:
    try:
        return customform.read_answers(business, given)
    except ValueError as problem:
        raise HTTPException(400, str(problem)) from None


def link_product(lead, products):
    """Connect the enquiry to our product list when the name is the same."""
    product = next((p for p in products if p.name.lower() == lead.product_name.lower()), None)
    lead.product = product
    if product and not lead.product_price:
        lead.product_price = product.price


def log(lead, kind, text):
    lead.activities.insert(0, Activity(kind=kind, text=text, at=config.now()))


def set_status(lead, status):
    """Change the status and keep the recovery result correct."""
    if status == lead.status:
        return
    lead.status = status
    if status in ("Responded", "Purchased") and lead.reason == "Not interested":
        lead.reason = ""
    if status == "Responded":
        lead.interactions += 1
    if status == "Not interested" and not lead.reason:
        lead.reason = "Not interested"
    if status == "Purchased":
        # Recovered = we knew why they did not buy, we followed up, and then they bought.
        lead.recovered = bool(lead.reason and lead.recovery_attempts)
        lead.purchased_at = config.now().date()
        log(lead, "status", "Recovered: purchased after a follow-up" if lead.recovered else "Purchased")
    else:
        lead.recovered, lead.purchased_at = False, None
        log(lead, "status", f"Status changed to {status}")


def merge_enquiry(lead, data: dict, products, business):
    """The same phone number asked again: keep one customer and add to their history."""
    answers = data.get("answers") or []
    details = [data.get("product_name") or "", *(f"{a['label']}: {a['value']}" for a in answers), actions.rupees(data["budget"]) + " budget" if data.get("budget") else "",
               data.get("notes") or ""]
    log(lead, "repeat", "Asked again" + (": " + ", ".join(d for d in details if d) if any(details) else ""))
    lead.interactions += 1
    asked = data.get("enquiry_date") or config.now().date()
    lead.enquiry_date = max(lead.enquiry_date, asked)
    if lead.last_follow_up and asked >= lead.last_follow_up.date():
        lead.last_follow_up = None  # they are waiting for a new answer, so they are due today
    if data.get("budget"):
        lead.budget = data["budget"]
    if data.get("email") and not lead.email:
        lead.email = data["email"]
    elif data.get("email") and data["email"] != lead.email:  # the public form must not replace a saved address
        log(lead, "note", f"They gave another email: {data['email']}")
    lead.needed_by = data.get("needed_by") or lead.needed_by
    closed = lead.status in config.CLOSED
    if closed:  # what they bought or refused needs no more follow-ups
        log(lead, "note", f"Before this: {lead.product_name or 'no product'} ({lead.status.lower()})")
        lead.other_products = ""
    if data.get("product_name") and data["product_name"].lower() != lead.product_name.lower():
        # The newest product decides the next step. The earlier open ones are mentioned in the same message.
        size = customform.wanted(lead, business)[1]
        last = f"{lead.product_name} ({size})" if lead.product_name and size else lead.product_name
        earlier = [p for p in (lead.other_products or "").split("\n") if p and not customform.same_product(last, customform.split_size(p)[0])]
        earlier = [p for p in [*earlier, last] if p and not customform.same_product(p, data["product_name"])]
        lead.other_products = "" if closed else "\n".join(dict.fromkeys(earlier[-10:]))
        lead.product_name, lead.product_price = data["product_name"], data.get("product_price")
        link_product(lead, products)
        if lead.answers:  # their size was for the earlier product
            log(lead, "note", "Before this, they said " + ", ".join(f"{a['label']}: {a['value']}" for a in lead.answers))
        lead.answers = answers
    elif answers:
        lead.answers = customform.join(lead.answers, answers)
    if lead.status == "Purchased":
        lead.previous_orders += 1
    if lead.status in config.CLOSED:  # a new enquiry starts fresh
        lead.status, lead.reason, lead.recovered, lead.purchased_at = "New", "", False, None
        lead.follow_up_count, lead.last_follow_up, lead.recovery_attempts = 0, None, 0


def create_lead(db, business, data: dict, products) -> Lead:
    lead = Lead(business_id=business.id, interactions=1, previous_orders=0, follow_up_count=0, recovery_attempts=0,
                recovered=False, **data)
    link_product(lead, products)
    if lead.status == "Purchased":
        lead.purchased_at = lead.enquiry_date
    if lead.status == "Not interested" and not lead.reason:
        lead.reason = "Not interested"
    log(lead, "created", f"Enquiry from {lead.source}")
    db.add(lead)
    return lead


# ---------- list, add, edit ----------

@router.get("/leads")
def list_leads(q: str = "", status: str = "", priority: str = "", source: str = "", reason: str = "", due: bool = False,
               sort: str = "score", page: int = 1,
               business: Business = Depends(current_business), db: Session = Depends(get_db)):
    query = db.query(Lead).filter(Lead.business_id == business.id)
    if status == "open":
        query = query.filter(Lead.status.not_in(config.CLOSED))
    elif status == "lost":
        query = query.filter(Lead.status != "Purchased", Lead.reason != "")
    elif status == "recovered":
        query = query.filter(Lead.recovered)
    elif status:
        query = query.filter(Lead.status == status)
    if source:
        query = query.filter(Lead.source == source)
    leads = query.all()
    words, digits = q.lower().split(), re.sub(r"\D", "", q)
    if words:
        leads = [l for l in leads if (len(digits) >= 4 and digits in l.phone)
                 or all(w in f"{l.name} {l.product_name} {l.other_products} {l.city} {l.notes}".lower() for w in words)]
    items = analyse(leads, business, products_of(db, business))
    if reason:  # a guessed reason counts too, but "lost" means the owner recorded it
        items = [i for i in items if reason == (i["reason"] or (i["guess"] or {}).get("reason"))]
    if priority:
        items = [i for i in items if i["recovery"] and i["recovery"]["priority"] == priority]
    if due:
        items = [i for i in items if i["follow_up_due"]]
    order = {"score": lambda i: (-(i["recovery"] or {"score": -1})["score"], -i["id"]),
             "chance": lambda i: (-(i["chance"] or {"percent": -1})["percent"], -i["id"]),
             "newest": lambda i: (-i["enquiry_date"].toordinal(), -i["id"])}
    items.sort(key=order.get(sort, order["score"]))
    page = max(1, page)
    return {"items": items[(page - 1) * PAGE:page * PAGE], "total": len(items), "page": page,
            "pages": max(1, -(-len(items) // PAGE))}


@router.post("/leads", status_code=201)
def add_lead(data: schemas.LeadIn, merge: bool = False,
             business: Business = Depends(current_business), db: Session = Depends(get_db)):
    products = products_of(db, business)
    values = data.model_dump() | {"answers": check_answers(business, data.answers)}
    with saving:
        existing = same_phone(db, business, data.phone)
        if existing and not merge:
            raise HTTPException(409, {"message": f"{existing.name} already has this phone number.", "lead_id": existing.id})
        if existing:
            merge_enquiry(existing, values, products, business)
            lead = existing
        else:
            lead = create_lead(db, business, values, products)
        db.commit()
    return full(lead, business, db)


@router.delete("/leads/sample")
def remove_sample(business: Business = Depends(current_business), db: Session = Depends(get_db)):
    leads = db.query(Lead).filter_by(business_id=business.id, is_sample=True).all()
    for lead in leads:
        db.delete(lead)
    db.commit()
    return {"removed": len(leads)}


@router.get("/leads/{lead_id}")
def get_lead(lead_id: int, business: Business = Depends(current_business), db: Session = Depends(get_db)):
    return full(find_lead(lead_id, business, db), business, db)


@router.patch("/leads/{lead_id}")
def edit_lead(lead_id: int, data: schemas.LeadEdit,
              business: Business = Depends(current_business), db: Session = Depends(get_db)):
    lead = find_lead(lead_id, business, db)
    changes = data.model_dump(exclude_unset=True)
    other = same_phone(db, business, changes.get("phone"), lead.id)
    if other:
        raise HTTPException(409, {"message": f"{other.name} already has this phone number.", "lead_id": other.id})
    status = changes.pop("status", None)
    if changes.get("answers") is not None:  # answers to questions that were removed from the form stay
        asked = {f["id"] for f in customform.fields_of(business)}
        kept = [a for a in lead.answers or [] if a["id"] not in asked]
        changes["answers"] = kept + check_answers(business, changes["answers"])
    done = changes.pop("done_product", "")
    if done:
        left = [p for p in lead.other_products.split("\n") if p != done]
        if len(left) < len(lead.other_products.split("\n")):
            log(lead, "note", f"No more follow-ups about {done}")
        lead.other_products = "\n".join(left)
    if changes.get("reason") and changes["reason"] != lead.reason:
        log(lead, "status", f"Reason for not purchasing: {changes['reason']}")
    for field, value in changes.items():
        setattr(lead, field, value)
    if "product_name" in changes:
        link_product(lead, products_of(db, business))
        lead.other_products = "\n".join(p for p in lead.other_products.split("\n") if not customform.same_product(p, lead.product_name))
    if status:
        set_status(lead, status)
    db.commit()
    return full(lead, business, db)


@router.delete("/leads/{lead_id}", status_code=204)
def delete_lead(lead_id: int, business: Business = Depends(current_business), db: Session = Depends(get_db)):
    db.delete(find_lead(lead_id, business, db))
    db.commit()


# ---------- follow-ups and messages ----------

@router.post("/leads/{lead_id}/message")
def make_message(lead_id: int, data: schemas.MessageIn,
                 business: Business = Depends(current_business), db: Session = Depends(get_db)):
    """Write one message for the owner to check. Nothing is sent from here."""
    lead = find_lead(lead_id, business, db)
    action = actions.recommend(lead, products_of(db, business), business)
    message, engine = ai.write_message(lead, business, action, data.language)
    followups.save_draft(lead, message, data.language, engine, ai.template(lead, business, action, data.language))
    db.commit()
    return full(lead, business, db)


@router.post("/leads/{lead_id}/followup")
def record_followup(lead_id: int, data: schemas.FollowUpIn,
                    business: Business = Depends(current_business), db: Session = Depends(get_db)):
    """The owner says they sent the message, so we count the follow-up."""
    lead = find_lead(lead_id, business, db)
    count_followup(lead, "followup", data.message or "Followed up with the customer")
    db.commit()
    return full(lead, business, db)


def count_followup(lead, kind, text):
    """Kind is "followup" (WhatsApp, sent by the owner) or "email" (sent by Zappr)."""
    now = config.now()
    if lead.follow_up_count == 0 and lead.response_hours is None:
        lead.response_hours = max(0.1, (now - lead.created_at).total_seconds() / 3600)
    lead.follow_up_count += 1
    lead.last_follow_up = now
    if lead.reason and lead.status != "Purchased":
        lead.recovery_attempts += 1
    if lead.status in ("New", "Pending"):
        lead.status = "Contacted"
    lead.draft = None
    log(lead, kind, text)


@router.post("/leads/{lead_id}/note")
def add_note(lead_id: int, data: schemas.NoteIn,
             business: Business = Depends(current_business), db: Session = Depends(get_db)):
    lead = find_lead(lead_id, business, db)
    log(lead, "note", data.text)
    db.commit()
    return full(lead, business, db)


@router.post("/extract")
def extract(data: schemas.PasteIn, business: Business = Depends(current_business), db: Session = Depends(get_db)):
    """Read a pasted WhatsApp or Instagram message. The owner checks the result before saving."""
    details, engine = ai.extract_lead(data.text, business, [p.name for p in products_of(db, business)], customform.fields_of(business))
    existing = same_phone(db, business, details["phone"])
    return {"details": details, "engine": engine,
            "existing": {"id": existing.id, "name": existing.name} if existing else None}


# ---------- CSV upload ----------

COLUMNS = {
    "name": ["name", "customer_name", "customer", "full_name"],
    "phone": ["phone", "phone_number", "mobile", "contact", "whatsapp", "contact_number", "mobile_number"],
    "email": ["email", "email_address", "email_id", "e_mail", "mail", "gmail"],
    "city": ["city", "location", "place"],
    "language": ["language", "preferred_language"],
    "product_name": ["product", "product_name", "interested_product", "item", "service", "product_category"],
    "product_price": ["price", "product_price", "quoted_price"],
    "budget": ["budget", "customer_budget"],
    "interest": ["interest", "customer_interest", "interest_level"],
    "source": ["source", "enquiry_source", "channel"],
    "enquiry_date": ["date", "enquiry_date"],
    "needed_by": ["needed_by", "needed_by_date", "event_date", "delivery_date"],
    "status": ["status", "current_status"],
    "reason": ["reason", "reason_not_purchased", "reason_for_not_purchasing"],
    "notes": ["notes", "note", "message", "remarks"],
}


def _date(text):
    for pattern in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%d-%m-%y", "%d/%m/%y", "%d %b %Y"):
        try:
            return datetime.strptime(text.strip()[:11].strip(), pattern).date()
        except ValueError:
            pass
    return None


def _choice(text, options, default):
    key = re.sub(r"[^a-z]", "", text.lower())
    return next((o for o in options if re.sub(r"[^a-z]", "", o.lower()) == key), default)


def _money(text):
    amount = textparse.parse_budget(text)
    return round(amount) if amount and 1 <= amount <= 100_000_000 else None


def _column(label):
    return re.sub(r"[^a-z]+", "_", (label or "").lower()).strip("_")


def read_row(row: dict, business) -> dict:
    def get(field):
        return next((row[c].strip() for c in COLUMNS[field] if (row.get(c) or "").strip()), "")

    status = _choice(get("status"), config.STATUSES, "")
    reason = _choice(get("reason"), config.REASONS, "")
    if not status:
        bought = (row.get("purchase_status") or "").strip().lower()
        status = "Purchased" if bought == "yes" else "Pending" if reason or bought == "no" else "New"
    extra = {}
    for field in customform.fields_of(business):  # a column with the same name as one of the shop's own questions
        try:
            extra |= {a["id"]: a for a in customform.read_answers(business, {field["id"]: row.get(_column(field["label"]), "")}, pick=True)}
        except ValueError:
            pass
    today = config.now().date()
    return {
        "answers": list(extra.values()), "needed_by": _date(get("needed_by")),
        "name": get("name")[:100], "phone": textparse.normalize_phone(get("phone")),
        "email": textparse.normalize_email(get("email")), "city": get("city")[:60],
        "language": _choice(get("language"), config.LANGUAGES, "English"), "product_name": get("product_name")[:160],
        "product_price": _money(get("product_price")), "budget": _money(get("budget")),
        "interest": _choice(get("interest"), config.INTERESTS, "Medium"),
        "source": _choice(get("source"), config.SOURCES, "Walk-in" if "shop" in get("source").lower() else "WhatsApp"),
        "enquiry_date": min(_date(get("enquiry_date")) or today, today),
        "status": status, "reason": reason, "notes": get("notes")[:2000],
    }


@router.post("/leads/csv")
def upload_csv(file: UploadFile = File(...), business: Business = Depends(current_business), db: Session = Depends(get_db)):
    raw = file.file.read(MAX_CSV_BYTES + 1)
    if len(raw) > MAX_CSV_BYTES:
        raise HTTPException(413, "This file is too big. The limit is 5 MB.")
    if raw[:2] == b"PK":
        raise HTTPException(400, "This is an Excel file. In Excel, choose Save As and pick CSV UTF-8.")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252", errors="replace")
    try:
        reader = csv.DictReader(io.StringIO(text, newline=""))
        headers = [_column(h) for h in reader.fieldnames or []]
        reader.fieldnames = headers
        if not set(headers) & set(COLUMNS["name"]):
            raise HTTPException(400, "The file needs a column called name. Download the sample file to see the format.")
        rows = [row for _, row in zip(range(MAX_CSV_ROWS + 1), reader)]
    except csv.Error:
        raise HTTPException(400, "This file could not be read as a CSV.") from None
    if len(rows) > MAX_CSV_ROWS:
        raise HTTPException(400, f"Please upload at most {MAX_CSV_ROWS:,} rows at a time.")

    products = products_of(db, business)
    with saving:
        known = {l.phone: l for l in db.query(Lead).filter(Lead.business_id == business.id, Lead.phone != "")}
        added = merged = skipped = 0
        for row in rows:
            data = read_row({k: v for k, v in row.items() if isinstance(k, str) and isinstance(v, str)}, business)
            if not data["name"]:
                skipped += 1
            elif data["phone"] in known:
                merge_enquiry(known[data["phone"]], data, products, business)
                merged += 1
            else:
                lead = create_lead(db, business, data, products)
                if lead.phone:
                    known[lead.phone] = lead
                added += 1
        db.commit()
    return {"added": added, "merged": merged, "skipped": skipped}
