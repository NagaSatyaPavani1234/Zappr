"""Recovery Priority Score: our own weighted rules. No AI is used here.

The score (0 to 100) says who the owner should contact first. It is not a promise that they will buy.
"""
from datetime import timedelta

from . import actions, config, customform

WEIGHTS = {"Interest": 15, "When they need it": 15, "Can we solve it?": 15, "Recent enquiry": 15, "Budget": 10,
           "Stock and size": 10, "Follow-up needed": 10, "Details given": 5, "Relationship": 5}
UNKNOWN = 0.5  # not told yet: half the points, so a short enquiry is not punished


def priority(score: int) -> str:
    return "High" if score >= 70 else "Medium" if score >= 45 else "Low"


def days_since(value) -> int:
    return max(0, (config.now().date() - (value.date() if hasattr(value, "date") else value)).days)


def days_to_due(lead) -> int:
    """0 = follow up today, 1 = tomorrow, -2 = two days late. A new enquiry is due on the day it arrives."""
    due = lead.last_follow_up.date() + timedelta(days=config.FOLLOW_UP_DAYS) if lead.last_follow_up else lead.enquiry_date
    return (due - config.now().date()).days


def follow_up_due(lead) -> bool:
    return lead.status not in config.CLOSED and days_to_due(lead) <= 0


def _interest(lead):
    share = {"High": 1.0, "Medium": 0.55, "Low": 0.15}.get(lead.interest, 0.55)
    return share, f"{lead.interest} interest in the product"


def _needed(lead):
    left = actions.days_left(lead)
    if left is None:
        return UNKNOWN, "No date given yet. Ask them"
    if left < 0:
        return 0.1, "The date they needed it has passed"
    share = next((s for limit, s in ((3, 1.0), (7, 0.9), (14, 0.75), (30, 0.6)) if left <= limit), 0.35)
    when = "today" if left == 0 else "tomorrow" if left == 1 else f"in {left} days"
    return share, f"They need it {when}, by {customform.day_text(lead.needed_by)}"


def _budget(lead, products, business):
    if not lead.budget or not lead.product_price:
        return UNKNOWN, "No budget given yet. Ask them" if lead.product_price else "We do not know the price of this product"
    short = lead.product_price - lead.budget
    if short <= 0:
        return 1.0, f"Their budget of {actions.rupees(lead.budget)} covers the price"
    why = f"The price is {actions.rupees(short)} above their budget"
    if short <= lead.product_price * 0.1:
        return 0.8, why + ", a small gap"
    if actions.within_budget(lead, products, customform.wanted(lead, business)[0]):
        return 0.6, why + ", but a cheaper option fits"
    return 0.2, why


def _stock(lead, business):
    size, phrase = customform.wanted(lead, business)
    if not lead.product:
        return UNKNOWN, "Not in your product list, so we cannot check"
    if not lead.product.in_stock:
        return 0.1, "Not available right now"
    fits = customform.fits(lead.product, size)
    if fits is False:
        return 0.2, f"Available, but not in {phrase}"
    if fits:
        return 1.0, f"Available in {phrase}"
    if size:
        return 0.8, f"Available. Check {phrase} yourself, or add it in Products"
    field = customform.stock_field(business)
    if field and lead.product.variants:
        return 0.8, f"Available. Ask them: {field['label'].lower()}"
    return 1.0, "Available now"


def _details(lead, business):
    """Budget, needed-by date and the shop's own questions."""
    given = {a["id"] for a in lead.answers or []}
    asked = [f["id"] in given for f in customform.fields_of(business)] + [bool(lead.budget), bool(lead.needed_by)]
    return sum(asked) / len(asked), f"{sum(asked)} of {len(asked)} details known"


def _recency(lead):
    days = days_since(lead.enquiry_date)
    share = next((s for limit, s in ((3, 1.0), (7, 0.8), (14, 0.6), (30, 0.35), (60, 0.15)) if days <= limit), 0.0)
    return share, "Enquired today" if days == 0 else f"Enquired {days} day{'s' if days != 1 else ''} ago"


def _follow_up(lead):
    if lead.last_follow_up is None:
        return 1.0, "They asked again and nobody has replied yet" if lead.follow_up_count else "Nobody has followed up yet"
    days = days_since(lead.last_follow_up)
    if days >= config.FOLLOW_UP_DAYS:
        share = 0.8 if lead.follow_up_count < 3 else 0.4
        return share, f"Last follow-up was {days} days ago ({lead.follow_up_count} so far)"
    return 0.2, "Followed up in the last few days"


def _relationship(lead):
    points = min(6, lead.previous_orders * 3) + min(4, lead.interactions)
    text = f"{lead.previous_orders} past order{'s' if lead.previous_orders != 1 else ''}"
    return points / 10, f"{text}, {lead.interactions} conversation{'s' if lead.interactions != 1 else ''}"


def guess_reason(lead, business) -> dict | None:
    """Why they may not have bought, worked out from what we know. Only a guess until the owner confirms it.

    It is never saved, and the dashboard counts only the reasons the owner recorded.
    """
    if lead.reason or lead.status in config.CLOSED:
        return None
    size, phrase = customform.wanted(lead, business)
    late = -days_to_due(lead)
    if lead.product and not lead.product.in_stock:
        reason, why = "Product unavailable", f"{lead.product.name} is not available right now"
    elif customform.fits(lead.product, size) is False:
        reason = "Size unavailable" if business.category not in config.NO_SIZES else "Product unavailable"
        why = f"{lead.product.name} is not in stock in {phrase}"
    elif lead.budget and lead.product_price and lead.budget < lead.product_price:
        reason, why = "High price", f"The price is {actions.rupees(lead.product_price - lead.budget)} above their budget"
    elif actions.slow_delivery(lead):
        reason, why = "Delivery concern", actions.slow_delivery(lead)
    elif late > 0:
        reason, why = "Missed follow-up", f"The follow-up is {late} day{'s' if late != 1 else ''} late"
    else:
        return None
    return {"reason": reason, "why": why}


def score(lead, products, business, action) -> dict | None:
    """The score with every factor explained. None once the customer has purchased."""
    if lead.status == "Purchased":
        return None
    if lead.status == "Not interested" or lead.reason == "Not interested":
        return {"score": 5, "priority": "Low", "factors": [
            {"name": "Customer's choice", "points": 5, "max": 100, "why": "The customer said they are not interested"}]}
    parts = {"Interest": _interest(lead), "When they need it": _needed(lead),
             "Can we solve it?": (action["solvable"], action["why"]), "Recent enquiry": _recency(lead),
             "Budget": _budget(lead, products, business), "Stock and size": _stock(lead, business),
             "Follow-up needed": _follow_up(lead), "Details given": _details(lead, business),
             "Relationship": _relationship(lead)}
    factors = [{"name": name, "points": round(share * WEIGHTS[name]), "max": WEIGHTS[name], "why": why}
               for name, (share, why) in parts.items()]
    total = sum(f["points"] for f in factors)
    return {"score": total, "priority": priority(total), "factors": factors}
