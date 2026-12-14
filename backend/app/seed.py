"""Sample products and sample enquiries, taken from backend/data/zappr_leads_v2.csv."""
import secrets
from datetime import datetime, time, timedelta

import pandas as pd
from sqlalchemy import select

from . import auth, config
from .models import Activity, Business, Draft, Lead, Product

# name, price, in stock, delivery days, details
CATALOGUE = {
    ("Boutique", "Clothing"): [("Cotton Printed Kurti", 899, True, 3, "Pure cotton, sizes S to XXL"),
                               ("Rayon Anarkali Kurti", 1299, True, 3, "Soft rayon, sizes S to XL"),
                               ("Chikankari Kurta Set", 1799, False, 4, "Hand embroidery, with palazzo"),
                               ("Georgette Party Dress", 2399, True, 4, "Lined georgette, sizes M to XL"),
                               ("Designer Lehenga Set", 3999, True, 7, "With dupatta, stitching included")],
    ("Boutique", "Sarees"): [("Soft Cotton Saree", 2099, True, 3, "With blouse piece, easy to wash"),
                             ("Mangalagiri Cotton Saree", 3399, True, 4, "Handloom with zari border"),
                             ("Pochampally Ikat Saree", 4599, True, 5, "Handwoven ikat, with blouse piece"),
                             ("Gadwal Silk Saree", 5999, False, 6, "Silk border, with blouse piece"),
                             ("Kanchi Pattu Saree", 9599, True, 7, "Pure silk with silk mark")],
    ("Cosmetics", "Cosmetics"): [("Matte Lipstick", 339, True, 3, "Long lasting, 8 shades"), ("Kajal and Liner Duo", 599, True, 3, "Smudge proof"),
                                 ("Liquid Foundation", 799, False, 3, "For medium to deep skin tones"), ("Eyeshadow Palette", 1099, True, 4, "12 colours"),
                                 ("Bridal Makeup Kit", 1599, True, 4, "Full kit with brushes")],
    ("Cosmetics", "Skincare"): [("Aloe Face Gel", 439, True, 3, "For all skin types"), ("Vitamin C Face Wash", 799, True, 3, "Gentle daily use"),
                                ("Sunscreen SPF 50", 999, True, 3, "No white cast"), ("Night Repair Cream", 1399, False, 4, "50 g jar"),
                                ("Skincare Gift Set", 1899, True, 4, "Face wash, serum and cream")],
    ("Electronics", "Electronics"): [("Bluetooth Speaker", 4199, True, 3, "12 hour battery"), ("Noise Cancelling Headphones", 6999, True, 3, "1 year warranty"),
                                     ("Smart Watch", 9099, False, 3, "Calls and heart rate"), ("Soundbar with Subwoofer", 14099, True, 5, "HDMI and Bluetooth"),
                                     ("Smart TV 32 inch", 21499, True, 5, "Free wall fitting")],
    ("Electronics", "Mobile"): [("Budget 4G Phone", 8399, True, 2, "4 GB RAM, 64 GB"), ("5G Phone 128 GB", 13399, True, 2, "6 GB RAM, 5000 mAh"),
                                ("5G Phone 256 GB", 17399, True, 3, "8 GB RAM, 50 MP camera"), ("Camera Phone Pro", 24599, False, 4, "OIS camera, fast charging"),
                                ("Flagship Phone", 40099, True, 4, "12 GB RAM, 256 GB")],
    ("Footwear", "Footwear"): [("Daily Wear Sandals", 799, True, 3, "Sizes 5 to 10"), ("Canvas Sneakers", 1099, True, 3, "Sizes 6 to 11"),
                               ("Running Shoes", 1599, True, 4, "Light sole, sizes 6 to 11"), ("Leather Formal Shoes", 2099, False, 4, "Real leather"),
                               ("Wedding Juttis", 3299, True, 5, "Hand embroidery")],
    ("Furniture", "Furniture"): [("Study Table", 8699, True, 6, "Engineered wood, free fitting"), ("Recliner Chair", 13099, True, 7, "3 positions"),
                                 ("Queen Bed with Storage", 17799, False, 9, "Solid wood frame"), ("3 Seater Sofa", 23599, True, 9, "5 fabric colours"),
                                 ("6 Seater Dining Set", 36699, True, 12, "Sheesham wood")],
    ("Jewellery", "Jewellery"): [("Silver Anklets", 5699, True, 4, "92.5 silver"), ("Silver Pooja Set", 8699, True, 4, "Hallmarked"),
                                 ("Temple Necklace Set", 12299, False, 5, "Gold plated silver"), ("Gold Nose Pin", 16699, True, 5, "BIS hallmark"),
                                 ("Gold Jhumkas", 26199, True, 6, "22 carat, BIS hallmark")],
    ("Salon", "Services"): [("Haircut and Styling", 489, True, 0, "45 minutes"), ("Cleanup and Facial", 799, True, 0, "60 minutes"),
                            ("Hair Spa", 1199, True, 0, "75 minutes"), ("Hair Colour", 1599, False, 0, "Ammonia free"),
                            ("Party Makeup", 2799, True, 0, "With hair styling")],
}
# Sizes (or storage, shades) in stock. L is sold out in the party dress, so the demo can show a missing size.
IN_STOCK = {"Cotton Printed Kurti": "S, M, L, XL, XXL", "Rayon Anarkali Kurti": "S, M, L, XL", "Chikankari Kurta Set": "S, M, L",
            "Georgette Party Dress": "M, XL", "Designer Lehenga Set": "S, M, L", "Daily Wear Sandals": "5 to 10", "Canvas Sneakers": "6 to 11",
            "Running Shoes": "7, 8, 10, 11", "Leather Formal Shoes": "7, 8, 9", "Wedding Juttis": "6, 7, 8",
            "Budget 4G Phone": "64 GB", "5G Phone 128 GB": "128 GB", "5G Phone 256 GB": "256 GB", "Camera Phone Pro": "256 GB",
            "Flagship Phone": "256 GB", "Matte Lipstick": "Red, Pink, Nude, Brown", "Liquid Foundation": "Medium, Deep"}
DELIVERY = {"Salon": "Home service is available within 10 km.", "Other": ""}
DEFAULT_DELIVERY = "Free delivery above ₹2,000. Cash on delivery is available."


def add_products(db, business) -> list[Product]:
    products = [Product(business_id=business.id, name=n, category=category, price=p, in_stock=s, delivery_days=d, details=t,
                        variants=IN_STOCK.get(n, ""))
                for (kind, category), items in CATALOGUE.items() if kind == business.category for n, p, s, d, t in items]
    db.add_all(products)
    db.flush()
    return products


def add_sample_leads(db, business, count=150) -> int:
    """Add enquiries of the same business type, from the last 60 days of our dataset.

    Names, interest, budgets and outcomes come from the dataset. Each one is linked to the sample product
    with the nearest price, and the budget keeps the same budget-to-price ratio.
    """
    by_kind = {}
    for product in db.query(Product).filter_by(business_id=business.id):
        by_kind.setdefault(product.category, []).append(product)
    data = pd.read_csv(config.DATASET, parse_dates=["enquiry_date"])
    data = data[(data.business_type == business.category) & (data.days_since_enquiry <= 60)
                & data.product_category.isin(list(by_kind))]
    data = data.sample(min(count, len(data)), random_state=7).sort_values("days_since_enquiry", ascending=False)
    now = config.now()

    for row in data.itertuples():
        options = [p for p in by_kind[row.product_category] if p.in_stock == row.product_available] or by_kind[row.product_category]
        product = min(options, key=lambda p: abs(p.price - row.product_price))
        days = int(row.days_since_enquiry)
        asked = datetime.combine((now - timedelta(days=days)).date(), time(10 + row.Index % 9, row.Index % 60))
        asked = min(asked, now)
        follow_ups = int(row.follow_up_count)
        last = now - timedelta(days=int(row.last_follow_up_days)) if follow_ups else None
        lead = Lead(
            business_id=business.id, name=row.customer_name, city=row.city, language=row.preferred_language,
            product_id=product.id, product_name=product.name, product_price=product.price,
            budget=round(row.customer_budget / row.product_price * product.price / 50) * 50,
            interest=row.customer_interest, source=row.enquiry_source, enquiry_date=asked.date(),
            discount_requested=bool(row.discount_requested), delivery_required=bool(row.delivery_required),
            previous_orders=int(row.previous_orders), interactions=int(row.customer_interactions),
            response_hours=float(row.response_time_hours), follow_up_count=follow_ups, last_follow_up=last,
            is_sample=True, created_at=asked)
        lead.activities.append(Activity(kind="created", text=f"Enquiry from {row.enquiry_source}", at=asked))
        if last:
            lead.activities.append(Activity(kind="followup", text="Followed up with the customer", at=max(last, asked)))

        if days <= 4 and row.purchase_status == "Yes":  # very recent: still deciding, so no reason yet
            lead.status = "Contacted" if follow_ups else "New"
        elif row.purchase_status == "Yes":
            lead.status, lead.purchased_at = "Purchased", asked.date() + timedelta(days=min(days, 2))
        else:
            lead.reason = row.reason_not_purchased
            if row.recovered == "Yes" and follow_ups:
                lead.status, lead.recovered, lead.recovery_attempts = "Purchased", True, follow_ups
                lead.purchased_at = max(last, asked).date()
            elif lead.reason == "Not interested":
                lead.status, lead.recovery_attempts = "Not interested", follow_ups
            else:
                lead.recovery_attempts = follow_ups
                lead.status = ("Responded" if row.Index % 3 == 0 else "Contacted") if follow_ups else "Pending"
        if lead.status == "Purchased":
            lead.activities.append(Activity(
                kind="status", text="Recovered: purchased after a follow-up" if lead.recovered else "Purchased",
                at=min(datetime.combine(lead.purchased_at, time(18)), now)))
        db.add(lead)
    return len(data)


# One made-up shop for each business type: the owner's name, then the shop's name.
DEMO_SHOPS = {"Boutique": ("Siri", "Siri Boutique"), "Jewellery": ("Lakshmi", "Lakshmi Demo Jewellers"),
              "Electronics": ("Kiran", "Kiran Demo Electronics"), "Furniture": ("Ravi", "Ravi Demo Furniture"),
              "Salon": ("Anjali", "Anjali Demo Salon"), "Cosmetics": ("Meghana", "Meghana Demo Cosmetics"),
              "Footwear": ("Suresh", "Suresh Demo Footwear")}


def create_demo(db, category="Boutique", own_copy=False) -> Business:
    """Open the demo shop of this business type. It is made the first time someone asks for it.

    On the live website every visitor gets `own_copy`, so nobody sees or spoils what another visitor typed.
    """
    business = None if own_copy else db.query(Business).filter_by(is_demo=True, category=category).first()
    if not business:
        owner, name = DEMO_SHOPS[category]
        slug = name.lower().replace(" demo", "").replace(" ", "-") + "-demo" + (f"-{secrets.token_hex(5)}" if own_copy else "")
        business = Business(
            email=f"{slug}@zappr.invalid", password_hash=auth.hash_password(secrets.token_hex(24)), name=name,
            owner_name=owner, category=category, slug=slug, delivery_info=DELIVERY.get(category, DEFAULT_DELIVERY), is_demo=True)
        db.add(business)
        db.flush()
        add_products(db, business)
        add_sample_leads(db, business)
        db.commit()
    return business


def remove_old_demos(db, days=3, most=80):
    """Live website only: demo copies nobody can open any more (a login lasts 3 days), and the oldest when there are too many."""
    demos = db.query(Business).filter_by(is_demo=True).order_by(Business.id.desc()).all()
    old = [b.id for n, b in enumerate(demos) if n >= most or b.created_at < config.now() - timedelta(days=days)]
    if old:
        theirs = select(Lead.id).where(Lead.business_id.in_(old))
        for table in (Activity, Draft):
            db.query(table).filter(table.lead_id.in_(theirs)).delete(synchronize_session=False)
        for table in (Lead, Product):
            db.query(table).filter(table.business_id.in_(old)).delete(synchronize_session=False)
        db.query(Business).filter(Business.id.in_(old)).delete(synchronize_session=False)
        db.commit()
