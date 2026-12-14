from datetime import date, datetime

from sqlalchemy import JSON, ForeignKey, Index, String, Text, false
from sqlalchemy.orm import Mapped, mapped_column, relationship

from . import config
from .db import Base


class Business(Base):
    """One business is one login."""
    __tablename__ = "businesses"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(200), unique=True)
    password_hash: Mapped[str] = mapped_column(String(200))
    recovery_hash: Mapped[str] = mapped_column(String(200), default="", server_default="")  # for a forgotten password, see recovery.py
    name: Mapped[str] = mapped_column(String(120))
    owner_name: Mapped[str] = mapped_column(String(80), default="")
    category: Mapped[str] = mapped_column(String(40))
    slug: Mapped[str] = mapped_column(String(60), unique=True)  # used in the QR form link
    delivery_info: Mapped[str] = mapped_column(String(300), default="")
    reply_email: Mapped[str] = mapped_column(String(200), default="", server_default="")  # blank = the login email
    form_fields: Mapped[list | None] = mapped_column(JSON(none_as_null=True))  # their own questions, see customform.py
    is_demo: Mapped[bool] = mapped_column(default=False)
    blocked: Mapped[bool] = mapped_column(default=False, server_default=false())  # set by the Zappr admin
    created_at: Mapped[datetime] = mapped_column(default=config.now)


class Product(Base):
    __tablename__ = "products"
    id: Mapped[int] = mapped_column(primary_key=True)
    business_id: Mapped[int] = mapped_column(ForeignKey("businesses.id"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    category: Mapped[str] = mapped_column(String(60), default="")
    price: Mapped[int]
    in_stock: Mapped[bool] = mapped_column(default=True)
    variants: Mapped[str] = mapped_column(String(300), default="", server_default="")  # sizes in stock: "S, M, L"
    delivery_days: Mapped[int] = mapped_column(default=3)
    details: Mapped[str] = mapped_column(String(300), default="")


class Lead(Base):
    """One customer enquiry."""
    __tablename__ = "leads"
    __table_args__ = (Index("ix_lead_business_phone", "business_id", "phone"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    business_id: Mapped[int] = mapped_column(ForeignKey("businesses.id"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    phone: Mapped[str] = mapped_column(String(20), default="")
    email: Mapped[str] = mapped_column(String(200), default="", server_default="")
    city: Mapped[str] = mapped_column(String(60), default="")
    language: Mapped[str] = mapped_column(String(20), default="English")
    product_id: Mapped[int | None] = mapped_column(ForeignKey("products.id", ondelete="SET NULL"))
    product_name: Mapped[str] = mapped_column(String(160), default="")
    product_price: Mapped[int | None]
    other_products: Mapped[str] = mapped_column(Text, default="", server_default="")  # asked about earlier, one per line
    budget: Mapped[int | None]
    interest: Mapped[str] = mapped_column(String(10), default="Medium")
    needed_by: Mapped[date | None]
    answers: Mapped[list | None] = mapped_column(JSON(none_as_null=True))  # to the shop's own questions: [{id, label, value}]
    source: Mapped[str] = mapped_column(String(20), default="WhatsApp")
    enquiry_date: Mapped[date] = mapped_column(default=lambda: config.now().date())
    status: Mapped[str] = mapped_column(String(20), default="New")
    reason: Mapped[str] = mapped_column(String(40), default="")  # why they did not purchase
    discount_requested: Mapped[bool] = mapped_column(default=False)
    delivery_required: Mapped[bool] = mapped_column(default=False)
    previous_orders: Mapped[int] = mapped_column(default=0)
    interactions: Mapped[int] = mapped_column(default=1)
    response_hours: Mapped[float | None]
    follow_up_count: Mapped[int] = mapped_column(default=0)
    last_follow_up: Mapped[datetime | None]
    recovery_attempts: Mapped[int] = mapped_column(default=0)  # follow-ups made after a reason was recorded
    recovered: Mapped[bool] = mapped_column(default=False)
    purchased_at: Mapped[date | None]
    notes: Mapped[str] = mapped_column(Text, default="")
    is_sample: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(default=config.now)

    product: Mapped[Product | None] = relationship()
    draft: Mapped["Draft | None"] = relationship(cascade="all, delete-orphan", uselist=False)
    activities: Mapped[list["Activity"]] = relationship(
        cascade="all, delete-orphan", order_by="Activity.at.desc(), Activity.id.desc()")


class Activity(Base):
    """History of an enquiry: created, follow-up or email sent, status changed, note added."""
    __tablename__ = "activities"
    id: Mapped[int] = mapped_column(primary_key=True)
    lead_id: Mapped[int] = mapped_column(ForeignKey("leads.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(20))
    text: Mapped[str] = mapped_column(Text, default="")
    at: Mapped[datetime] = mapped_column(default=config.now)


class Draft(Base):
    """A follow-up message that is written and waiting for the owner to check and send."""
    __tablename__ = "drafts"
    id: Mapped[int] = mapped_column(primary_key=True)
    lead_id: Mapped[int] = mapped_column(ForeignKey("leads.id", ondelete="CASCADE"), unique=True)
    text: Mapped[str] = mapped_column(Text)
    language: Mapped[str] = mapped_column(String(20))
    engine: Mapped[str] = mapped_column(String(10))  # gemini or template
    basis: Mapped[str] = mapped_column(Text)  # our own draft it came from, to notice when the details change
    edited: Mapped[bool] = mapped_column(default=False)
    written_at: Mapped[datetime] = mapped_column(default=config.now)


class Usage(Base):
    """How many Gemini requests were made each day, for the admin page."""
    __tablename__ = "usage"
    day: Mapped[date] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(30), primary_key=True)
    count: Mapped[int] = mapped_column(default=0)
