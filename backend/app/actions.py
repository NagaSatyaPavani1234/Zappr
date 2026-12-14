"""Next-Best-Action engine: simple rules that look at the recorded reason, the budget and the product list."""
from . import config, customform
from .textparse import match_product


def rupees(amount) -> str:
    """1234567 -> ₹12,34,567 (Indian commas)."""
    text = str(int(amount))
    head, tail = text[:-3], text[-3:]
    while head:
        tail, head = head[-2:] + "," + tail, head[:-2]
    return "₹" + tail


def _others_in_category(lead, products, size=""):
    """In-stock products of the same kind as the one the customer asked about, without those that miss their size."""
    asked = lead.product
    if not asked and lead.product_name:  # typed by hand: find the closest name in the product list
        name = match_product(lead.product_name, [p.name for p in products])
        asked = next((p for p in products if name and p.name == name), None)
    if not asked:
        return []
    return [p for p in products if p.in_stock and p.id != lead.product_id and p.category == asked.category
            and customform.fits(p, size) is not False]


def within_budget(lead, products, size="", limit=3):
    """Cheaper in-stock products the customer can afford, closest to the budget first."""
    if not lead.budget:
        return []
    found = [p for p in _others_in_category(lead, products, size) if p.price <= lead.budget]
    return sorted(found, key=lambda p: -p.price)[:limit]


def similar(lead, products, size="", limit=3):
    """In-stock products of the same kind, closest in price. Affordable ones come first."""
    target = lead.product_price or lead.budget or 0
    budget = lead.budget or float("inf")
    return sorted(_others_in_category(lead, products, size), key=lambda p: (p.price > budget, abs(p.price - target)))[:limit]


def _result(code, title, detail, why, solvable, products=()):
    return {"code": code, "title": title, "detail": detail, "why": why, "solvable": solvable,
            "products": [{"id": p.id, "name": p.name, "price": p.price, "details": p.details} for p in products]}


def _price(lead, products, size):
    budget = rupees(lead.budget) if lead.budget else "the budget"
    cheaper = within_budget(lead, products, size)
    if cheaper:
        return _result("cheaper", "Suggest a lower-priced alternative",
                       f"Show {cheaper[0].name} at {rupees(cheaper[0].price)}. It fits their budget of {budget}.",
                       f"In-stock products fit their budget of {budget}", 0.95, cheaper)
    return _result("offer", "Offer EMI or a small discount",
                   "No in-stock product of this kind fits their budget. Offer part payment, EMI or a discount you are comfortable with.",
                   "The price is above their budget and no cheaper option is in stock", 0.5)


def _no_size(lead, products, size, phrase):
    """The product is there, but not in the size they need."""
    name = lead.product_name or "this product"
    options = [p for p in similar(lead, products, size, limit=50) if customform.fits(p, size)][:3]
    if options:
        return _result("similar", f"Suggest a similar one in {phrase}",
                       f"{name} is not in stock in {phrase}. Show {options[0].name} at {rupees(options[0].price)}, which is.",
                       f"Not in stock in {phrase}, but a similar one is", 0.8, options)
    return _result("restock", f"Tell them when {phrase} is back",
                   f"{name} is not in stock in {phrase}, and no similar one is. Ask if you can message them when it arrives.",
                   f"Not in stock in {phrase}, and no similar one is", 0.4)


def days_left(lead) -> int | None:
    """Days until the customer needs it. None when they did not say."""
    return (lead.needed_by - config.now().date()).days if lead.needed_by else None


def _unavailable(lead, products, size):
    options = similar(lead, products, size)
    if options:
        return _result("similar", "Suggest a similar available product",
                       f"Show {options[0].name} at {rupees(options[0].price)}, which is in stock now.",
                       "Their product is not available, but similar ones are in stock", 0.8, options)
    return _result("restock", "Tell them when it is back in stock",
                   "Nothing similar is in stock. Ask if you can message them when it arrives.",
                   "Their product is not available and nothing similar is in stock", 0.35)


# A salon sells services, so the same advice needs other words.
SALON_WORDS = [("No in-stock product of this kind", "No available service of this kind"), ("In-stock products fit", "Available services fit"),
               ("no cheaper option is in stock", "no cheaper service is available"), ("similar available product", "similar available service"),
               ("which is in stock now", "which is available now"), ("Their product is not available, but similar ones are in stock", "Their service is not available, but similar ones are"),
               ("Tell them when it is back in stock", "Tell them when it is available again"),
               ("Nothing similar is in stock. Ask if you can message them when it arrives.", "Nothing similar is available. Ask if you can message them when it is."),
               ("Their product is not available and nothing similar is in stock", "Their service is not available and nothing similar is"),
               ("Tell them it is in stock now", "Tell them it is available now"), ("The product they wanted is back in stock", "The service they wanted is available again"),
               ("Give clear delivery information", "Give clear home service information"), ("Tell them the delivery time and charges clearly.", "Tell them the home service area and charges clearly."),
               ("A delivery doubt can", "A home service doubt can"), ("Share product details", "Share service details"),
               ("ask if they would like to order", "ask if they would like to book"), ("brings repeat orders", "brings repeat visits")]


def earlier_products(lead, products, suggested=()) -> list[dict]:
    """What we can say about the other products this customer asked about and has not bought yet."""
    found, used = [], set(suggested)
    for name in filter(None, (lead.other_products or "").split("\n")):
        product, size = next((p for p in products if p.name.lower() == name.lower()), None), ""
        if not product:
            plain, size = customform.split_size(name)
            product = next((p for p in products if p.name.lower() == plain.lower()), None)
        missing = product and (not product.in_stock or customform.fits(product, size) is False)
        item = {"name": name, "code": "plain", "option": "", "price": None}
        if product:
            near = [p for p in products if p.in_stock and p.category == product.category and p.id not in used | {product.id, lead.product_id}
                    and customform.fits(p, size) is not False]
            cheaper = [p for p in near if lead.budget and p.price <= lead.budget < product.price]
            if missing:
                option = min(near, key=lambda p: (p.price > (lead.budget or p.price), abs(p.price - product.price)), default=None)
                item["code"] = "similar" if option else "restock"
            elif cheaper:
                option = max(cheaper, key=lambda p: p.price)
                item["code"] = "cheaper"
            else:
                option = None
                item |= {"code": "available", "price": product.price}
            if option:
                used.add(option.id)
                item |= {"option": option.name, "price": option.price}
        found.append(item)
    return found


def recommend(lead, products, business) -> dict:
    """One clear action for this enquiry, in words that fit the business."""
    action = _recommend(lead, products, business)
    closed = action["code"] in ("thanks", "stop")
    left = days_left(lead)
    if not closed and left is not None and left >= 0:
        wait = lead.product.delivery_days if lead.product and lead.delivery_required else 0
        action["detail"] += f" They need it by {customform.day_text(lead.needed_by)}" + (
            f", but delivery takes about {wait} days. Offer faster delivery or pickup." if wait > left else ".")
    action["also"] = [] if closed else earlier_products(lead, products, [p["id"] for p in action["products"][:1]])
    if business.category == "Salon":
        for old, new in SALON_WORDS:
            for key in ("title", "detail", "why"):
                action[key] = action[key].replace(old, new)
    return action


def slow_delivery(lead) -> str:
    """Why delivery may stop this customer, or "" when it should not."""
    if not lead.delivery_required or not lead.product:
        return ""
    days, left = lead.product.delivery_days, days_left(lead)
    if left is not None and 0 <= left < days:
        return f"They need it in {left} day{'s' if left != 1 else ''}, but delivery takes about {days}"
    return f"They need delivery, and it takes about {days} days" if days >= config.SLOW_DELIVERY_DAYS else ""


def _delivery(lead, business):
    days = lead.product.delivery_days if lead.product else None
    facts = " ".join(filter(None, [f"{lead.product.name} takes about {days} days." if days else "", business.delivery_info]))
    return _result("delivery", "Give clear delivery information", facts or "Tell them the delivery time and charges clearly.",
                   "A delivery doubt can be cleared with one message", 0.8)


def _recommend(lead, products, business) -> dict:
    """The first matching rule wins."""
    stock_problem = lead.product is not None and not lead.product.in_stock
    size, phrase = customform.wanted(lead, business)
    has_size = customform.fits(lead.product, size)
    over_budget = bool(lead.budget and lead.product_price and lead.budget < lead.product_price)

    if lead.status == "Purchased":
        return _result("thanks", "Thank them and ask for feedback",
                       "A thank-you message brings repeat orders and referrals.", "Already purchased", 0)
    if lead.status == "Not interested" or lead.reason == "Not interested":
        return _result("stop", "Do not follow up now",
                       "They said no. Respect that, and contact them only if they ask again.", "Not interested", 0)
    if lead.reason == "Size unavailable" and has_size and not stock_problem:
        return _result("back", "Tell them their size is in stock now",
                       f"{lead.product.name} is available in {phrase}. Let them know first.",
                       f"{phrase[0].upper() + phrase[1:]} is in stock", 1.0, [lead.product])
    if not stock_problem and (has_size is False or (lead.reason == "Size unavailable" and size)):
        return _no_size(lead, products, size, phrase)
    if lead.reason == "Size unavailable":
        return _result("size", "Tell them when their size is back",
                       "Check the size in stock. If it is still missing, show a similar product in their size.",
                       "The size can come back, or a similar product may fit", 0.7, similar(lead, products))
    if lead.reason == "Product unavailable" or stock_problem:
        if lead.product and lead.product.in_stock:
            return _result("back", "Tell them it is in stock now",
                           f"{lead.product.name} is available again. Let them know first.",
                           "The product they wanted is back in stock", 1.0, [lead.product])
        return _unavailable(lead, products, size)
    if lead.reason == "High price":
        return _price(lead, products, size)
    if lead.reason == "Delivery concern":
        return _delivery(lead, business)
    if lead.reason == "Needs more info":
        return _result("info", "Share product details",
                       "Send photos, " + (f"price ({rupees(lead.product_price)})" if lead.product_price else "price")
                       + (f" and details: {lead.product.details}" if lead.product and lead.product.details else " and details."),
                       "They only need more information", 0.9, [lead.product] if lead.product else [])
    if over_budget:
        return _price(lead, products, size)
    if lead.status == "Responded":
        return _result("close", "Continue the conversation and close the sale",
                       "They replied. Answer their question and ask if they would like to order.",
                       "They are already talking to you", 1.0)
    if not lead.reason and slow_delivery(lead):
        return _delivery(lead, business)
    if lead.follow_up_count and lead.last_follow_up is None:
        return _result("contact", "Reply to their new enquiry",
                       "They asked again after your last message and are waiting for an answer.",
                       "They came back by themselves", 1.0)
    if lead.follow_up_count == 0:
        return _result("contact", "Contact the customer now",
                       "They showed interest but nobody has followed up yet.",
                       "A missed follow-up is the easiest problem to fix", 1.0)
    return _result("remind", "Send a polite follow-up",
                   "No reply yet. Send one short and friendly reminder.", "They have not replied yet", 0.6)
