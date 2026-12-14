# Zappr leads dataset v2 — data dictionary

`zappr_leads_v2.csv`: 3,000 synthetic enquiries for Indian small businesses (AP and Telangana cities), dated 15 Aug to 13 Dec 2026. 53.6% bought and 46.4% did not. All names are fictional and there are no phone numbers. `generate_dataset.py` (seed 42) recreates the file exactly.

## Enquiry and customer
| Column | Type | Meaning |
|---|---|---|
| lead_id | text | `ZP00001`… unique ID |
| customer_name | text | Fictional Indian name |
| city | text | Hyderabad, Vijayawada, Visakhapatnam, Guntur, Warangal, Tirupati, Nellore, Kakinada, Rajahmundry, Karimnagar |
| preferred_language | text | Telugu / English / Hindi (language to use for the AI follow-up message) |
| enquiry_date | date | YYYY-MM-DD |
| days_since_enquiry | int | Days from enquiry to 14 Dec 2026 |
| business_type | text | Boutique, Cosmetics, Electronics, Furniture, Jewellery, Salon, Footwear |
| enquiry_source | text | WhatsApp, Instagram, Walk-in, Phone, Website, Referral |
| product_category | text | Each business type has its own categories (Boutique: Clothing or Sarees, Electronics: Mobile or Electronics, and so on) |
| product_price | int ₹ | Realistic for the category (Cosmetics ₹159 to ₹3k, Mobile ₹7k to ₹70k, Furniture ₹3k to ₹90k) |
| customer_budget | int ₹ | What the customer said they can spend |
| customer_interest | text | High / Medium / Low |
| discount_requested | bool | Customer asked for a discount |
| product_available | bool | In stock at enquiry time |
| delivery_required | bool | Customer needs delivery (never for Salon services) |
| delivery_days | int | Promised delivery time, 0 if no delivery |
| previous_orders | int | Past orders from this customer |
| response_time_hours | float | Hours the business took to reply first |
| customer_interactions | int | Messages or visits so far |
| follow_up_done | bool | Business followed up at least once |
| follow_up_count | int | Number of follow-ups (0 if none) |
| last_follow_up_days | int / blank | Days since the last follow-up (blank if none) |

## Outcome
| Column | Type | Meaning |
|---|---|---|
| purchase_status | Yes/No | **Target for the "chance to buy %" model** |
| reason_not_purchased | text / blank | Only when No: High price, Size unavailable, Product unavailable, Delivery concern, Needs more info, Missed follow-up, Not interested |
| recovery_action | text / blank | Next best action for that reason (for example High price leads to "Offer discount / EMI option") |
| recovered | Yes/No / blank | Only when No: whether the recovery attempt won the customer back (about 33% overall, Not interested about 8%, Missed follow-up about 47%) |

## How the outcome was generated
Each row's chance of buying comes from a logistic formula plus random noise. These things raise it: budget at or above the price, High interest, the product being in stock, more previous orders, a fast reply, more interactions, follow-ups (up to 3), and Walk-in or Referral source. These lower it: budget below the price, a long delivery time, asking for a discount, Instagram or Website source, and slow replies with no follow-up. The reason is chosen from weights that make sense: a low budget points to High price, an out-of-stock item to Product unavailable, Low interest to Not interested, and no follow-up with a slow reply to Missed follow-up.

## Model notes
- **Features for the buy model:** every Enquiry and customer column except lead_id, customer_name, enquiry_date and last_follow_up_days. Also add `budget_ratio = customer_budget / product_price`, which is the strongest signal.
- **Do NOT use** reason_not_purchased, recovery_action or recovered as features, because they are only known after the outcome (leakage).
- Test results on a 25% held-out split: Logistic Regression AUC 0.78, Random Forest 0.77, Gradient Boosting 0.78, with about 71% accuracy. The original file scored about 0.64.
- `recovered` can train an optional second model, "chance to recover", on the No rows using reason, interest, days_since_enquiry and previous_orders.
