"""What the frontend may send. Anything else is rejected before it reaches the database."""
import re
import secrets
from datetime import date, timedelta
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

from . import config, textparse


def _phone(value: str) -> str:
    if not value.strip():
        return ""
    phone = textparse.normalize_phone(value)
    if not phone:
        raise ValueError("Please enter a 10-digit phone number")
    return phone


def _not_future(value: date) -> date:
    if value > config.now().date():
        raise ValueError("The enquiry date cannot be in the future")
    return value


def _needed_by(value: date | None) -> date | None:
    if value and abs((value - config.now().date()).days) > 730:
        raise ValueError("Please check the needed-by date")
    return value


def _coming(value: date | None) -> date | None:
    if value and value < config.now().date() - timedelta(days=1):  # one day of slack for other time zones
        raise ValueError("The needed-by date has already passed")
    return _needed_by(value)


def _email(value: str) -> str:
    value = value.strip().lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[a-z]{2,}", value):
        raise ValueError("Please enter a valid email")
    return value


def _customer_email(value: str) -> str:
    if not value.strip():
        return ""
    email = textparse.normalize_email(value)
    if not email:
        raise ValueError("Please enter a valid email, or leave it empty")
    return email


Phone = Annotated[str, Field(max_length=25), AfterValidator(_phone)]
Email = Annotated[str, Field(max_length=200), AfterValidator(_email)]
CustomerEmail = Annotated[str, Field(max_length=200), AfterValidator(_customer_email)]
Rupees = Annotated[int, Field(ge=1, le=100_000_000)]
Status = Literal[tuple(config.STATUSES)]
Reason = Literal[tuple(config.REASONS) + ("",)]
Source = Literal[tuple(config.SOURCES)]
Language = Literal[tuple(config.LANGUAGES)]
Interest = Literal[tuple(config.INTERESTS)]
Category = Literal[tuple(config.CATEGORIES)]
NeededBy = Annotated[date | None, AfterValidator(_needed_by)]
Answers = Annotated[dict[Annotated[str, Field(max_length=20)], Annotated[str, Field(max_length=200)]], Field(max_length=30)]


class Clean(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)


class Forgot(Clean):
    email: Email


class Reset(Clean):
    email: Email
    code: str = Field(min_length=6, max_length=30)
    password: str = Field(min_length=8, max_length=128)


class PasswordChange(Clean):
    current: str = Field(max_length=128)
    password: str = Field("", max_length=128)

    @model_validator(mode="after")
    def long_enough(self):
        if self.password and len(self.password) < 8:
            raise ValueError("The new password needs at least 8 characters")
        return self


class FormField(Clean):
    """One question the owner adds to the customer form."""
    id: str = Field("", max_length=20, pattern=r"^[a-z0-9_]*$")
    label: str = Field(min_length=1, max_length=40)
    type: Literal["text", "number", "choice", "date"] = "text"
    options: list[Annotated[str, Field(max_length=40)]] = Field([], max_length=30)
    required: bool = False
    say: bool = True  # may be mentioned in follow-up messages
    stock: bool = False  # compared with the Products list

    @model_validator(mode="after")
    def check(self):
        self.options = list(dict.fromkeys(o for o in self.options if o)) if self.type == "choice" else []
        if self.type == "choice" and len(self.options) < 2:
            raise ValueError(f"Add at least 2 choices for {self.label}")
        self.stock = self.stock and self.type in ("text", "choice")
        self.id = self.id or "q" + secrets.token_hex(4)
        return self


def _form(fields: list[FormField]) -> list[FormField]:
    if len({f.label.lower() for f in fields}) < len(fields) or len({f.id for f in fields}) < len(fields):
        raise ValueError("Two questions have the same name")
    if sum(f.stock for f in fields) > 1:
        raise ValueError("Only one question can be checked against your products")
    return fields


FormFields = Annotated[list[FormField], Field(max_length=10), AfterValidator(_form)]


class FormIn(BaseModel):
    fields: FormFields


class Register(Clean):
    business_name: str = Field(min_length=2, max_length=120)
    owner_name: str = Field("", max_length=80)
    category: Category
    email: Email
    password: str = Field(min_length=8, max_length=128)
    sample_data: bool = False
    form_fields: FormFields | None = None


class DemoIn(BaseModel):
    category: Category = "Boutique"


class Login(Clean):
    email: str = Field(max_length=200)
    password: str = Field(max_length=128)


class BlockIn(BaseModel):
    blocked: bool


class BusinessEdit(Clean):
    name: str = Field(min_length=2, max_length=120)
    owner_name: str = Field("", max_length=80)
    reply_email: CustomerEmail = ""
    delivery_info: str = Field("", max_length=300)


class ProductIn(Clean):
    name: str = Field(min_length=2, max_length=120)
    category: str = Field("", max_length=60)
    price: Rupees
    in_stock: bool = True
    variants: str = Field("", max_length=300)
    delivery_days: int = Field(3, ge=0, le=90)
    details: str = Field("", max_length=300)


class LeadIn(Clean):
    name: str = Field(min_length=1, max_length=100)
    phone: Phone = ""
    email: CustomerEmail = ""
    city: str = Field("", max_length=60)
    language: Language = "English"
    product_name: str = Field("", max_length=160)
    product_price: Rupees | None = None
    budget: Rupees | None = None
    interest: Interest = "Medium"
    needed_by: NeededBy = None
    answers: Answers = {}
    source: Source = "WhatsApp"
    enquiry_date: Annotated[date, AfterValidator(_not_future)] = Field(default_factory=lambda: config.now().date())
    status: Status = "New"
    reason: Reason = ""
    discount_requested: bool = False
    delivery_required: bool = False
    notes: str = Field("", max_length=2000)


class LeadEdit(Clean):
    """Only the fields that are sent are changed."""
    name: str = Field(None, min_length=1, max_length=100)
    phone: Phone = None
    email: CustomerEmail = None
    city: str = Field(None, max_length=60)
    language: Language = None
    product_name: str = Field(None, max_length=160)
    product_price: Rupees | None = None
    done_product: str = Field(None, max_length=160)  # an earlier product that needs no more follow-ups
    budget: Rupees | None = None
    interest: Interest = None
    needed_by: NeededBy = None
    answers: Answers = None
    source: Source = None
    enquiry_date: Annotated[date, AfterValidator(_not_future)] = None
    status: Status = None
    reason: Reason = None
    discount_requested: bool = None
    delivery_required: bool = None
    notes: str = Field(None, max_length=2000)


class PublicLead(Clean):
    """The QR and Instagram form that customers fill in."""
    name: str = Field(min_length=2, max_length=100)
    phone: Annotated[str, Field(min_length=10, max_length=25), AfterValidator(_phone)]
    email: CustomerEmail = ""
    city: str = Field("", max_length=60)
    language: Language = "English"
    product_name: str = Field("", max_length=160)
    budget: Rupees | None = None
    interest: Interest | Literal[""] = ""
    needed_by: Annotated[date | None, AfterValidator(_coming)] = None
    answers: Answers = {}
    delivery_required: bool = False
    message: str = Field("", max_length=500)
    from_instagram: bool = False


class PasteIn(Clean):
    text: str = Field(min_length=3, max_length=4000)


class MessageIn(BaseModel):
    language: Language


class WriteAllIn(BaseModel):
    language: Language | Literal[""] = ""  # blank = each customer's own language


class DraftIn(Clean):
    text: str = Field(min_length=1, max_length=1500)


class EmailIn(Clean):
    lead_id: int
    text: str = Field(min_length=1, max_length=1500)


class EmailAllIn(BaseModel):
    messages: list[EmailIn] = Field(min_length=1, max_length=config.EMAIL_DAILY_LIMIT)


class FollowUpIn(Clean):
    message: str = Field("", max_length=1500)


class NoteIn(Clean):
    text: str = Field(min_length=1, max_length=1000)
