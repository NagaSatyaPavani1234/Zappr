"""Built-in rules that read a message without AI. Used when Gemini is not available."""
import re

INDIAN_CITIES = [
    "Hyderabad", "Secunderabad", "Vijayawada", "Visakhapatnam", "Vizag", "Guntur", "Tirupati", "Nellore",
    "Kurnool", "Rajahmundry", "Kakinada", "Warangal", "Karimnagar", "Khammam", "Nizamabad", "Anantapur",
    "Kadapa", "Ongole", "Eluru", "Bengaluru", "Bangalore", "Chennai", "Mumbai", "Pune", "Delhi", "Kolkata",
    "Ahmedabad", "Jaipur", "Lucknow", "Nagpur", "Kochi", "Coimbatore", "Mysuru", "Surat", "Indore",
]
# Telugu word endings change with grammar, so these are the parts that stay the same.
CITY_NATIVE = {
    "హైదరాబాద": "Hyderabad", "విజయవాడ": "Vijayawada", "గుంటూర": "Guntur", "విశాఖ": "Visakhapatnam",
    "తిరుపతి": "Tirupati", "వరంగల": "Warangal", "हैदराबाद": "Hyderabad", "दिल्ली": "Delhi", "मुंबई": "Mumbai",
    "विजयवाड़ा": "Vijayawada", "पुणे": "Pune", "बेंगलुरु": "Bengaluru",
}
HIGH_URGENCY = [
    "urgent", "urgently", "asap", "immediately", "today", "tomorrow", "this week", "right away", "ready to",
    "finalise", "finalize", "confirm", "వెంటనే", "అర్జెంట్", "ఈరోజు", "రేపు", "ఈ వారం", "तुरंत", "जल्दी", "आज",
    "इस हफ्ते", "ventane", "twaraga", "tvaraga", "ee roju", "repu", "turant", "jaldi",
]
LOW_URGENCY = [
    "just looking", "just checking", "no hurry", "no rush", "next year", "later", "someday", "only enquiry",
    "తర్వాత", "తొందర లేదు", "बाद में", "अगले साल", "tarvata", "baad mein", "not interested",
]
TELUGU_WORDS = {"naa", "peru", "kavali", "naaku", "naku", "undi", "cheyandi", "cheppandi", "entha", "maa", "meeru",
                "memu", "nenu", "ventane", "ekkada", "ela", "garu", "repu", "chestara", "kaavali", "ki"}
HINDI_WORDS = {"mera", "naam", "chahiye", "mujhe", "hai", "kitna", "hum", "aap", "karna", "jaldi", "humein",
               "kya", "mein", "batao", "bataiye", "turant", "ke", "liye"}


def normalize_phone(value) -> str:
    """Return digits with the country code, e.g. 919000000000. Empty when it is not a phone number."""
    raw = re.sub(r"\.0$", "", str(value or "").strip())  # Excel can turn a number into 9000000000.0
    international = raw.startswith("+")
    digits = re.sub(r"\D", "", raw)
    if digits.startswith("00"):
        digits, international = digits[2:], True
    if international:
        return digits if 8 <= len(digits) <= 15 else ""
    if len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    if len(digits) == 10:
        return "91" + digits
    if len(digits) == 12 and digits.startswith("91"):
        return digits
    return ""


UNITS = {
    "crore": 1e7, "crores": 1e7, "cr": 1e7, "కోటి": 1e7, "కోట్లు": 1e7, "करोड़": 1e7,
    "lakhs": 1e5, "lakh": 1e5, "lacs": 1e5, "lac": 1e5, "l": 1e5, "లక్షలు": 1e5, "లక్షల": 1e5, "లక్ష": 1e5, "लाख": 1e5,
    "thousand": 1e3, "k": 1e3, "వేలు": 1e3, "వేల": 1e3, "हज़ार": 1e3, "हजार": 1e3,
}
_UNIT = "|".join(sorted(map(re.escape, UNITS), key=len, reverse=True))
_NUMBER = r"(\d[\d,]*(?:\.\d+)?)"
_WITH_UNIT = re.compile(rf"{_NUMBER}\s*({_UNIT})(?![a-z])", re.I)
_WITH_SIGN = re.compile(rf"(?:₹|\brs\.?|\binr|\brupees)\s*{_NUMBER}", re.I)
_AFTER_WORD = re.compile(rf"(?:budget|బడ్జెట్|बजट)\D{{0,15}}{_NUMBER}", re.I)


def parse_budget(value) -> float | None:
    """Read '5 lakhs', '50k', '₹2,50,000' or 250000 as rupees."""
    if value is None or value == "" or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value) if 0 < value < 1e12 else None
    text = str(value).strip()
    match = _WITH_UNIT.search(text)
    if match:
        amount = float(match.group(1).replace(",", "")) * UNITS[match.group(2).lower()]
    else:
        match = _WITH_SIGN.search(text) or _AFTER_WORD.search(text) or re.fullmatch(_NUMBER, text)
        if not match:
            return None
        amount = float(match.group(1).replace(",", ""))
    return amount if 0 < amount < 1e12 else None


def detect_language(text: str) -> str:
    if re.search(r"[ఀ-౿]", text):
        return "Telugu"
    if re.search(r"[ऀ-ॿ]", text):
        return "Hindi"
    words = set(re.findall(r"[a-z]+", text.lower()))
    telugu, hindi = len(words & TELUGU_WORDS), len(words & HINDI_WORDS)
    if max(telugu, hindi) >= 2:
        return "Telugu" if telugu >= hindi else "Hindi"
    return "English"


def _has(text: str, words: list[str]) -> bool:
    return any(re.search(rf"(?<![a-z]){re.escape(word)}(?![a-z])", text) for word in words)


def guess_urgency(text: str) -> str:
    low = text.lower()
    if _has(low, LOW_URGENCY):
        return "low"
    if _has(low, HIGH_URGENCY):
        return "high"
    return "medium"


_LATIN_NAME = r"([A-Za-z][A-Za-z.]*(?:\s+[A-Za-z][A-Za-z.]*){0,2})"
NAME_PATTERNS = [
    rf"\b(?:my name is|name is|this is|i am|i'm|myself|name\s*[:\-])\s*{_LATIN_NAME}",
    rf"\b(?:naa peru|na peru|mera naam)\s+{_LATIN_NAME}",
    r"(?:నా పేరు|నేను)\s+([ఀ-౿]+)",
    r"(?:मेरा नाम|मैं)\s+([ऀ-ॿ]+)",
    rf"(?:regards|thanks|thank you)\s*,?\s*\n\s*{_LATIN_NAME}",
]
NOT_NAMES = {"looking", "interested", "from", "a", "an", "the", "in", "planning", "searching", "regarding", "ready",
             "not", "and", "my", "need", "i", "we", "hai", "here", "at", "for", "to", "naaku", "naku", "maa", "mujhe"}


def _find_name(text: str) -> str:
    for pattern in NAME_PATTERNS:
        match = re.search(pattern, text, re.I)
        if not match:
            continue
        words = []
        for word in match.group(1).split():
            if word.lower() in NOT_NAMES or (words and word.isascii() and not word[0].isupper()):
                break
            words.append(word)
        if words:
            name = " ".join(words).strip(" .")
            return name.title() if name.islower() else name
    return ""


DELIVERY_WORDS = ["delivery", "deliver", "courier", "ship", "shipping", "parcel", "డెలివరీ", "डिलीवरी"]
DISCOUNT_WORDS = ["discount", "offer", "last price", "best price", "final price", "less price", "reduce", "negotiable",
                  "తగ్గింపు", "డిస్కౌంట్", "छूट", "डिस्काउंट", "taggistara", "kam karo"]
REASON_WORDS = {
    "Not interested": ["not interested", "don't need", "do not need", "bought elsewhere", "stop messaging", "vaddu"],
    "High price": ["too expensive", "costly", "high price", "price is high", "price is more", "ekkuva", "mehenga"],
    "Size unavailable": ["size not available", "no size", "size unavailable", "my size"],
    "Product unavailable": ["out of stock", "not available", "no stock", "sold out"],
    "Delivery concern": ["late delivery", "delivery late", "delivery charges", "delivery charge", "how many days"],
    "Needs more info": ["more details", "more info", "more photos", "send photos", "send pics", "which material"],
}
BUYING_WORDS = ["buy", "order", "book", "need", "advance", "confirm", "want", "price", "kavali", "chahiye",
                "కావాలి", "चाहिए", "available", "cod"]


def guess_interest(text: str) -> str:
    low = text.lower()
    if _has(low, REASON_WORDS["Not interested"]) or guess_urgency(text) == "low":
        return "Low"
    hits = sum(_has(low, [word]) for word in BUYING_WORDS)
    return "High" if hits >= 2 or guess_urgency(text) == "high" else "Medium"


def match_product(text: str, names: list[str]) -> str:
    """The product whose name shares the most words with the message."""
    words = set(re.findall(r"[a-z]{3,}", text.lower()))
    words |= {w[:-1] for w in words if w.endswith("s")}
    best, best_hits = "", 0
    for name in names:
        hits = len(words & set(re.findall(r"[a-z]{3,}", name.lower())))
        if hits > best_hits:
            best, best_hits = name, hits
    return best


MONTHS = {
    "English": ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"],
    "Telugu": ["జనవరి", "ఫిబ్రవరి", "మార్చి", "ఏప్రిల్", "మే", "జూన్", "జులై", "ఆగస్టు", "సెప్టెంబర్", "అక్టోబర్", "నవంబర్", "డిసెంబర్"],
    "Hindi": ["जनवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून", "जुलाई", "अगस्त", "सितंबर", "अक्टूबर", "नवंबर", "दिसंबर"],
}


def normalize_email(value) -> str:
    """Return the address in small letters. Empty when it is not one plain email address."""
    email = str(value or "").strip().lower()
    good = re.fullmatch(r"[a-z0-9_%+'-]+(\.[a-z0-9_%+'-]+)*@([a-z0-9]([a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,}", email)
    return email if good and len(email) <= 200 else ""


def find_email(text: str) -> str:
    found = re.search(r"[\w.%+'-]+@[\w-]+(\.[\w-]+)+", text, re.ASCII)
    return normalize_email(found.group().strip(".'-")) if found else ""


def find_phone(text: str) -> str:
    found = (normalize_phone(m.group()) for m in re.finditer(r"\+?\d[\d\s\-()]{8,16}\d", text))
    return next((p for p in found if p), "")


def extract(text: str, product_names: list[str]) -> dict:
    """Pull the enquiry details out of free text using patterns."""
    low = text.lower()
    city = next((c for c in INDIAN_CITIES if re.search(rf"\b{c}\b", text, re.I)), "")
    city = city or next((english for native, english in CITY_NATIVE.items() if native in text), "")
    return {
        "name": _find_name(text),
        "city": "Visakhapatnam" if city == "Vizag" else city,
        "product_name": match_product(text, product_names),
        "budget": parse_budget(text),
        "interest": guess_interest(text),
        "language": detect_language(text),
        "discount_requested": _has(low, DISCOUNT_WORDS),
        "delivery_required": _has(low, DELIVERY_WORDS),
        "reason": next((r for r, words in REASON_WORDS.items() if _has(low, words)), ""),
    }
