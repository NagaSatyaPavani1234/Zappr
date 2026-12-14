"""The extra questions each business adds to its own customer form, and the customers' answers."""
import re
from datetime import date

from . import config
from .textparse import MONTHS

LETTER_SIZES = ["xs", "s", "m", "l", "xl", "xxl", "3xl", "4xl"]


def _q(id, label, options=(), stock=False, say=True):
    return {"id": id, "label": label, "type": "choice" if options else "text", "options": list(options),
            "required": False, "say": say, "stock": stock}


# Ideas for each business type. The owner keeps, changes or removes them.
SUGGESTED = {
    "Boutique": [_q("size", "Size", ["XS", "S", "M", "L", "XL", "XXL", "3XL", "Free size"], stock=True), _q("colour", "Colour")],
    "Footwear": [_q("size", "Size", [str(n) for n in range(4, 13)], stock=True), _q("colour", "Colour")],
    "Jewellery": [_q("metal", "Metal", ["Gold", "Silver", "Gold plated", "Diamond"]),
                  _q("occasion", "Occasion", ["Wedding", "Festival", "Gift", "Daily wear"], say=False)],
    "Electronics": [_q("storage", "Storage", ["64 GB", "128 GB", "256 GB", "512 GB"], stock=True), _q("brand", "Brand or model")],
    "Furniture": [_q("size", "Size"), _q("material", "Material", ["Solid wood", "Engineered wood", "Metal", "Fabric"])],
    "Cosmetics": [_q("shade", "Shade", stock=True), _q("skin", "Skin type", ["Normal", "Dry", "Oily", "Sensitive"], say=False)],
    "Salon": [_q("time", "Preferred time", ["Morning", "Afternoon", "Evening"])],
    "Other": [],
}


def fields_of(business) -> list[dict]:
    """A shop that never changed its form uses the ideas for its business type."""
    return SUGGESTED.get(business.category, []) if business.form_fields is None else business.form_fields


def stock_field(business) -> dict | None:
    """The one question (for example Size) that we compare with the Products list."""
    return next((f for f in fields_of(business) if f["stock"]), None)


def read_answers(business, given: dict, strict=False, pick=False) -> list[dict]:
    """Check what was typed. `strict` is for customers: required questions and the fixed choices count.
    `pick` is for text we read ourselves: the choice may be in other letters, like "m" for "M"."""
    answers = []
    for field in fields_of(business):
        value = " ".join(str(given.get(field["id"]) or "").split())[:100]
        if not value:
            if strict and field["required"]:
                raise ValueError(f"Please fill in {field['label']}.")
            continue
        if pick and field["type"] == "choice":
            value = next((o for o in field["options"] if o.lower() == value.lower()), "")
            if not value:
                continue
        if strict and field["type"] == "choice" and value not in field["options"]:
            raise ValueError(f"Please choose {field['label']} from the list.")
        if field["type"] == "number" and not re.fullmatch(r"-?\d{1,12}(\.\d{1,4})?", value):
            raise ValueError(f"{field['label']} must be a number.")
        if field["type"] == "date":
            try:
                value = date.fromisoformat(value).isoformat()
            except ValueError:
                raise ValueError(f"{field['label']} must be a date.") from None
        answers.append({"id": field["id"], "label": field["label"], "value": value})
    return answers


def join(old, new) -> list[dict]:
    """New answers replace old ones to the same question. The rest is kept."""
    ids = {a["id"] for a in new}
    return [a for a in old or [] if a["id"] not in ids] + new


def day_text(day: date, language="English") -> str:
    return f"{day.day} {MONTHS[language][day.month - 1]}"


SIZE_WORD = {"Telugu": "సైజ్", "Hindi": "साइज़"}


def _phrase(answer, language) -> str:
    """"M" alone is not clear, so it becomes "size M". "Maroon" can stay as it is."""
    value, label = answer["value"], answer["label"]
    if re.fullmatch(r"\d{4}-\d\d-\d\d", value):
        return f"{label} {day_text(date.fromisoformat(value), language)}"
    if len(value) > 3 and not value.replace(".", "").isdigit():
        return value
    return f"{SIZE_WORD.get(language, 'size') if label.lower() == 'size' else label} {value}"


def wanted(lead, business, language="English") -> tuple[str, str]:
    """The size (or other stock question) this customer needs: ("M", "size M")."""
    field = stock_field(business)
    answer = next((a for a in lead.answers or [] if field and a["id"] == field["id"]), None)
    return (answer["value"], _phrase(answer, language)) if answer else ("", "")


def spoken(lead, business, language) -> str:
    """The answers the owner wants in messages, like "size M, Maroon"."""
    say = {f["id"] for f in fields_of(business) if f["say"]}
    return ", ".join(_phrase(a, language) for a in lead.answers or []
                     if a["id"] in say and f" {a['value']} ".lower() not in f" {lead.product_name} ".lower())


def split_size(line: str) -> tuple[str, str]:
    """An earlier product is saved with its size: "Party Dress (size L)" -> ("Party Dress", "size L")."""
    found = re.fullmatch(r"(.+) \((.+)\)", line)
    return (found[1], found[2]) if found else (line, "")


def same_product(line: str, name: str) -> bool:
    return name.lower() in (line.lower(), split_size(line)[0].lower())


# ---------- is this size in stock? ----------

def _sizes(text: str) -> set[str]:
    """"S to XL, 3XL" -> {s, m, l, xl, 3xl}"""
    found = set()
    for part in re.split(r"[,;/\n]| and | or ", text.lower()):
        part = re.sub(r"\b(sizes?|uk|only)\b|\s", "", part)
        part = {"xxxl": "3xl", "2xl": "xxl", "xxxxl": "4xl", "small": "s", "medium": "m", "large": "l",
                "freesize": "free", "onesize": "free"}.get(part, part)
        ends = re.fullmatch(r"(\w+?)(?:to|-)(\w+)", part)
        if ends and ends[1] in LETTER_SIZES and ends[2] in LETTER_SIZES:
            found |= set(LETTER_SIZES[LETTER_SIZES.index(ends[1]):LETTER_SIZES.index(ends[2]) + 1])
        elif ends and ends[1].isdigit() and ends[2].isdigit() and 0 <= int(ends[2]) - int(ends[1]) <= 60:
            found |= {str(n) for n in range(int(ends[1]), int(ends[2]) + 1)}
        elif part:
            found.add(part)
    return found


def fits(product, value: str) -> bool | None:
    """True or False when the shop lists the sizes of this product, None when we cannot know."""
    want, have = _sizes(value), _sizes(product.variants or "") if product else set()
    if not want or not have or want == {"free"}:
        return None
    if "free" in have or want & have:
        return True
    # "128" and "128 GB", or "Red" and "Cherry Red". Letter sizes must match exactly: XL is not XXL.
    long = lambda names: [n for n in names if len(n) >= 3 and n not in LETTER_SIZES]
    return any(a in b or b in a for a in long(want) for b in long(have))


def find_in_text(text: str, fields: list[dict]) -> dict:
    """Answers we can read from a pasted message without AI. Short options like M need the word "size" beside them."""
    found = {}
    for field in fields:
        label = re.escape(field["label"])
        for option in sorted(field["options"], key=len, reverse=True):
            word = re.escape(option)
            pattern = rf"\b{word}\b" if len(option) > 3 else rf"\b{label}\s*(?:is|:|-)?\s*{word}\b|\b{word}\s+{label}\b"
            if re.search(pattern, text, re.I):
                found[field["id"]] = option
                break
    return found


def sensible_day(value) -> date | None:
    """A needed-by date read by AI. Wrong or past dates are dropped."""
    try:
        day = date.fromisoformat(str(value or ""))
    except ValueError:
        return None
    return day if 0 <= (day - config.now().date()).days <= 730 else None
