"""Zappr backend: accounts, products, dashboard, the public QR form, and the website files."""
import re
import secrets
import socket
import threading
from collections import Counter
from contextlib import asynccontextmanager
from datetime import timedelta

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import inspect, text
from sqlalchemy.orm import Session

from . import admin, ai, auth, config, customform, followups, leads, mailer, ml, recovery, schemas, seed
from .auth import current_business, limit, visitor
from .db import Base, SessionLocal, engine, get_db
from .models import Business, Lead, Product


def add_new_columns():
    """Older databases do not have these columns yet."""
    added = set()
    for table, name, kind in (("leads", "email", "VARCHAR(200) NOT NULL DEFAULT ''"),
                              ("leads", "other_products", "TEXT NOT NULL DEFAULT ''"),
                              ("businesses", "blocked", "BOOLEAN NOT NULL DEFAULT FALSE"),
                              ("businesses", "reply_email", "VARCHAR(200) NOT NULL DEFAULT ''"),
                              ("businesses", "form_fields", "JSON"),
                              ("businesses", "recovery_hash", "VARCHAR(200) NOT NULL DEFAULT ''"),
                              ("products", "variants", "VARCHAR(300) NOT NULL DEFAULT ''"),
                              ("leads", "needed_by", "DATE"), ("leads", "answers", "JSON")):
        if name not in {column["name"] for column in inspect(engine).get_columns(table)}:
            with engine.begin() as db:
                db.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {kind}"))
            added.add(name)
    if "variants" in added:  # the demo shops opened before this get their sample sizes too
        with SessionLocal() as db:
            for product in db.query(Product).join(Business, Product.business_id == Business.id).filter(Business.is_demo):
                product.variants = seed.IN_STOCK.get(product.name, "")
            db.commit()


@asynccontextmanager
async def lifespan(_):
    Base.metadata.create_all(engine)
    add_new_columns()
    ml.get()
    if config.DEMO_LOGIN and not config.PUBLIC_DEMO:
        with SessionLocal() as db:
            seed.create_demo(db)
    yield


app = FastAPI(title="Zappr", lifespan=lifespan)
app.add_middleware(GZipMiddleware, minimum_size=1000)  # pages open faster on a phone

_demo_lock = threading.Lock()


# ---------- accounts ----------

def about(business) -> dict:
    return {"name": business.name, "owner_name": business.owner_name, "category": business.category,
            "email": "" if business.is_demo else business.email, "delivery_info": business.delivery_info,
            "reply_email": mailer.reply_address(business), "is_demo": business.is_demo,
            "fields": customform.fields_of(business), "reasons": config.reasons_for(business.category)}


def _demo_allowed(request) -> bool:
    return config.PUBLIC_DEMO or (config.DEMO_LOGIN and mailer.here(request))


@app.get("/api/options")
def options(request: Request):
    return {"categories": config.CATEGORIES, "sources": config.SOURCES, "statuses": config.STATUSES,
            "reasons": config.REASONS, "languages": config.LANGUAGES, "suggested_fields": customform.SUGGESTED, "interests": config.INTERESTS,
            "demos": list(seed.DEMO_SHOPS) if _demo_allowed(request) else [],
            "online_demo": config.PUBLIC_DEMO, "reset_by_email": recovery.by_email()}


@app.post("/api/auth/register", status_code=201)
def register(data: schemas.Register, request: Request, db: Session = Depends(get_db)):
    limit(f"register:{visitor(request)}", 10)
    if db.query(Business).filter_by(email=data.email).first():
        raise HTTPException(409, "This email already has an account. Please log in.")
    slug = re.sub(r"[^a-z0-9]+", "-", data.business_name.lower()).strip("-")[:40] or "shop"
    business = Business(
        email=data.email, password_hash=auth.hash_password(data.password), name=data.business_name,
        owner_name=data.owner_name, category=data.category, slug=f"{slug}-{secrets.token_hex(3)}",
        form_fields=None if data.form_fields is None else [f.model_dump() for f in data.form_fields],
        delivery_info=seed.DELIVERY.get(data.category, seed.DEFAULT_DELIVERY) if data.sample_data else "")
    db.add(business)
    db.flush()
    if data.sample_data and data.category != "Other":
        seed.add_products(db, business)
        seed.add_sample_leads(db, business)
    code = recovery.new_code(business)
    db.commit()
    return {"token": auth.make_token(business), "business": about(business), "recovery_code": code}


@app.post("/api/auth/login")
def login(data: schemas.Login, request: Request, db: Session = Depends(get_db)):
    limit(f"login:{visitor(request)}", 20)
    business = db.query(Business).filter_by(email=data.email.lower()).first()
    if not business or not auth.check_password(data.password, business.password_hash):
        if config.ADMIN_READY and data.email.strip().lower() == config.ADMIN_EMAIL and mailer.here(request):
            raise HTTPException(400, "This page is for shops. To log in as the Zappr admin, click Zappr admin below.")
        raise HTTPException(400, "The email or password is wrong." + (
            " This trial website erases accounts when it restarts, so you may need to register again." if config.PUBLIC_DEMO else ""))
    if business.blocked:
        raise HTTPException(403, auth.BLOCKED)
    return {"token": auth.make_token(business), "business": about(business)}


@app.post("/api/auth/demo")
def demo(request: Request, data: schemas.DemoIn = schemas.DemoIn(), db: Session = Depends(get_db)):
    if not _demo_allowed(request):
        raise HTTPException(403, "The demo only opens on the computer that runs Zappr.")
    if data.category not in seed.DEMO_SHOPS:
        raise HTTPException(404, "There is no demo shop for this business type.")
    if config.PUBLIC_DEMO:
        limit(f"demo:{visitor(request)}", 20)
    with _demo_lock:  # two quick clicks must not make the same shop twice
        if config.PUBLIC_DEMO:
            seed.remove_old_demos(db)
        business = seed.create_demo(db, data.category, own_copy=config.PUBLIC_DEMO)
    if business.blocked:
        raise HTTPException(403, auth.BLOCKED)
    return {"token": auth.make_token(business), "business": about(business)}


@app.get("/api/me")
def me(business: Business = Depends(current_business), db: Session = Depends(get_db)):
    samples = db.query(Lead).filter_by(business_id=business.id, is_sample=True).count()
    return about(business) | {"gemini": ai.status(), "sample_leads": samples}


@app.put("/api/me")
def edit_me(data: schemas.BusinessEdit, business: Business = Depends(current_business), db: Session = Depends(get_db)):
    business.name, business.owner_name, business.delivery_info = data.name, data.owner_name, data.delivery_info
    business.reply_email = "" if data.reply_email == business.email else data.reply_email
    db.commit()
    return about(business)


@app.put("/api/me/form")
def edit_form(data: schemas.FormIn, business: Business = Depends(current_business), db: Session = Depends(get_db)):
    """The shop's own questions. The same QR code shows the new form at once."""
    business.form_fields = [f.model_dump() for f in data.fields]
    db.commit()
    return about(business)


# ---------- products ----------

def _product(p) -> dict:
    return {"id": p.id, "name": p.name, "category": p.category, "price": p.price, "in_stock": p.in_stock, "variants": p.variants,
            "delivery_days": p.delivery_days, "details": p.details}


def _find_product(product_id, business, db) -> Product:
    product = db.get(Product, product_id)
    if not product or product.business_id != business.id:
        raise HTTPException(404, "This product was not found.")
    return product


def _check_name(name, business, db, not_id=0):
    if any(p.name.lower() == name.lower() and p.id != not_id for p in leads.products_of(db, business)):
        raise HTTPException(409, "You already have a product with this name.")


@app.get("/api/products")
def list_products(business: Business = Depends(current_business), db: Session = Depends(get_db)):
    return [_product(p) for p in leads.products_of(db, business)]


@app.post("/api/products", status_code=201)
def add_product(data: schemas.ProductIn, business: Business = Depends(current_business), db: Session = Depends(get_db)):
    _check_name(data.name, business, db)
    product = Product(business_id=business.id, **data.model_dump())
    db.add(product)
    db.flush()
    # Connect enquiries that already typed this product name.
    for lead in db.query(Lead).filter_by(business_id=business.id, product_id=None):
        if lead.product_name.lower() == product.name.lower():
            lead.product_id, lead.product_price = product.id, lead.product_price or product.price
    db.commit()
    return _product(product)


@app.put("/api/products/{product_id}")
def edit_product(product_id: int, data: schemas.ProductIn,
                 business: Business = Depends(current_business), db: Session = Depends(get_db)):
    product = _find_product(product_id, business, db)
    _check_name(data.name, business, db, product.id)
    if data.name != product.name:
        db.query(Lead).filter_by(product_id=product.id).update({"product_name": data.name})
    for field, value in data.model_dump().items():
        setattr(product, field, value)
    db.commit()
    return _product(product)


@app.delete("/api/products/{product_id}", status_code=204)
def delete_product(product_id: int, business: Business = Depends(current_business), db: Session = Depends(get_db)):
    product = _find_product(product_id, business, db)
    db.query(Lead).filter_by(product_id=product.id).update({"product_id": None})
    db.delete(product)
    db.commit()


# ---------- dashboard and model ----------

@app.get("/api/dashboard")
def dashboard(business: Business = Depends(current_business), db: Session = Depends(get_db)):
    rows = db.query(Lead).filter_by(business_id=business.id).all()
    items = leads.analyse(rows, business, leads.products_of(db, business))
    bought = [i for i in items if i["status"] == "Purchased"]
    at_risk = [i for i in items if i["reason"]]  # a reason for not purchasing was recorded
    lost = [i for i in at_risk if i["status"] != "Purchased"]
    followed = [i for i in at_risk if i["recovery_attempts"]]
    recovered = [i for i in items if i["recovered"]]
    high = [i for i in items if i["recovery"] and i["recovery"]["priority"] == "High"]
    due = [i for i in items if i["follow_up_due"]]

    # Eight full weeks that end today, so the newest week is never half empty. 0 = the last 7 days.
    today = config.now().date()
    asked = Counter((today - i["enquiry_date"]).days // 7 for i in items)
    sold = Counter((today - i["purchased_at"]).days // 7 for i in bought if i["purchased_at"])

    reasons = Counter(i["reason"] for i in at_risk).most_common()
    sources = []
    for source in config.SOURCES:
        group = [i for i in items if i["source"] == source]
        if group:
            wins = sum(i["status"] == "Purchased" for i in group)
            sources.append({"name": source, "total": len(group), "bought": wins, "rate": round(wins / len(group) * 100)})

    insight = ""
    if reasons:
        name, count = reasons[0]
        insight = f"{name} is the most common reason customers did not buy: {count} of {len(at_risk)}."
        fit = sum(i["action"]["code"] == "cheaper" for i in lost)
        if fit:
            insight += f" You have a cheaper option available for {fit} customer{'s' if fit != 1 else ''} with a budget problem."
    return {
        "totals": {"enquiries": len(items), "converted": len(bought), "lost": len(lost), "pending": len(due),
                   "high_priority": len(high), "attempts": sum(i["recovery_attempts"] for i in items),
                   "recovered": len(recovered), "recovered_value": sum(i["product_price"] or 0 for i in recovered),
                   "conversion": round(len(bought) / len(items) * 100) if items else 0},
        "trend": [{"from": today - timedelta(days=n * 7 + 6), "to": today - timedelta(days=n * 7),
                   "enquiries": asked[n], "purchases": sold[n]} for n in range(7, -1, -1)],
        "reasons": [{"name": n, "count": c} for n, c in reasons],
        "sources": sorted(sources, key=lambda s: -s["rate"]),
        "funnel": [{"name": "Did not buy at first", "count": len(at_risk)},
                   {"name": "Followed up", "count": len(followed)},
                   {"name": "Replied or purchased", "count": sum(i["status"] in ("Responded", "Purchased") for i in followed)},
                   {"name": "Recovered", "count": len(recovered)}],
        "insight": insight,
        "top": sorted((i for i in items if i["follow_up_due"]), key=lambda i: -i["recovery"]["score"])[:5],
    }


@app.get("/api/model")
def model_report(_: Business = Depends(current_business)):
    return ml.get()["report"]


# ---------- the public form (QR code and Instagram bio link) ----------

def _website() -> str:
    """The address a customer's phone can open: the real website, or this computer on the shop's Wi-Fi."""
    if config.PUBLIC_URL:
        return config.PUBLIC_URL
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("8.8.8.8", 80))  # UDP: sends nothing, only asks Windows which address is used
            address = s.getsockname()[0]
        except OSError:
            address = "localhost"
    return f"http://{address}:{config.PORT}"


@app.get("/api/links")
def links(business: Business = Depends(current_business)):
    form = f"{_website()}/f/{business.slug}"
    return {"walk_in": form, "instagram": form + "?from=instagram", "online": bool(config.PUBLIC_URL)}


def _by_slug(slug, db) -> Business:
    business = db.query(Business).filter_by(slug=slug).first()
    if not business:
        raise HTTPException(404, "This form was not found.")
    if business.blocked:
        raise HTTPException(403, "This shop is not taking enquiries right now.")
    return business


@app.get("/api/public/{slug}")
def public_form(slug: str, db: Session = Depends(get_db)):
    business = _by_slug(slug, db)
    return {"name": business.name, "category": business.category, "products": [p.name for p in leads.products_of(db, business)],
            "fields": [{k: f[k] for k in ("id", "label", "type", "options", "required")} for f in customform.fields_of(business)]}


@app.post("/api/public/{slug}", status_code=201)
def public_submit(slug: str, data: schemas.PublicLead, request: Request, db: Session = Depends(get_db)):
    business = _by_slug(slug, db)
    limit(f"form:{visitor(request)}", 20)
    try:
        answers = customform.read_answers(business, data.answers, strict=True)
    except ValueError as problem:
        raise HTTPException(400, str(problem)) from None
    products = leads.products_of(db, business)
    values = data.model_dump(exclude={"message", "from_instagram"}) | {
        "source": "Instagram" if data.from_instagram else "Walk-in", "notes": data.message,
        "enquiry_date": config.now().date(), "answers": answers}
    with leads.saving:
        existing = leads.same_phone(db, business, data.phone)
        if existing:
            leads.merge_enquiry(existing, values, products, business)
            existing.interest = data.interest or existing.interest
        else:
            leads.create_lead(db, business, values | {"interest": data.interest or "Medium", "status": "New", "reason": ""}, products)
        db.commit()
    return {"ok": True}  # never tell a stranger if the number was already saved


app.include_router(leads.router)
app.include_router(followups.router)
app.include_router(mailer.router)
app.include_router(admin.router)
app.include_router(recovery.router)


# ---------- the website itself (built by "npm run build") ----------

@app.api_route("/api/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"], include_in_schema=False)
def unknown_api(path: str):
    raise HTTPException(404, "Not found")


app.mount("/assets", StaticFiles(directory=config.FRONTEND_DIST / "assets", check_dir=False), name="assets")


@app.api_route("/{path:path}", methods=["GET", "HEAD"], include_in_schema=False)
def website(path: str):
    if path == "favicon.svg":
        return FileResponse(config.FRONTEND_DIST / path)
    page = config.FRONTEND_DIST / "index.html"
    if not page.exists():
        raise HTTPException(503, "The website is not built yet. Run start.bat.")
    return FileResponse(page, headers={"Cache-Control": "no-cache"})
