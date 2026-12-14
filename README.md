# Zappr

Small shops get enquiries all day, on Instagram, on WhatsApp and from people who walk in. Many of those people ask the price and leave. Maybe it was over their budget, maybe their size was sold out, or maybe the shop just forgot to reply.

Zappr helps the shop win those customers back. It keeps every enquiry in one place, shows who to contact first and why, suggests what to offer, and helps write the message in Telugu, Hindi or English. The owner reads each message and decides whether to send it.

We built it for Buildathon 2026.

## What it can do

- **Collect enquiries** from a QR code form, an Instagram link, a pasted chat message, a CSV file, or typed in by the owner.
- **Fit any business.** Boutiques, jewellers, salons, electronics shops and others each choose their own extra questions, like size, metal or preferred time.
- **Recovery score** out of 100 from nine factors, with the points and the reason for each one.
- **Best next step**, such as showing a cheaper product that is in stock, or a similar one in the customer's size.
- **Chance to buy %** from a machine learning model.
- **Follow-up messages** for everyone who is due, written in one click. If a customer asked about three products, they get one message about all three.
- **WhatsApp and email.** WhatsApp opens with the message filled in. Emails go out only after the owner confirms.
- **Dashboard** with lost and recovered customers, common reasons, and which source brings buyers.
- **Admin page** to see every business on Zappr as counts only, and to block one if needed.

## Built with

React, Vite and Tailwind CSS for the website. Python, FastAPI and SQLite for the backend. scikit-learn for the prediction, and the Gemini API for reading and writing messages.

## Run it on Windows

1. Install [Python 3.12](https://www.python.org/downloads/) (tick "Add to PATH") and [Node.js](https://nodejs.org/).
2. Download this project and double-click `start.bat`. The first time takes a few minutes. Keep that window open.
3. Your browser opens http://localhost:8000. Pick a demo shop to look around, or register your own business.

It works without any keys. Messages then come from our own templates, and the email buttons stay off.

### Add your keys (optional)

`start.bat` creates a private file called `backend\.env`. Open it in Notepad, fill in what you need, save, and double-click `start.bat` again.

| Setting | What it is for |
|---|---|
| `GEMINI_API_KEY` | Better messages. Get a free key from https://aistudio.google.com/apikey |
| `GMAIL_ADDRESS`, `GMAIL_APP_PASSWORD` | Sending emails |
| `ADMIN_EMAIL`, `ADMIN_PASSWORD` | The admin page at http://localhost:8000/admin. Use 8 or more letters and numbers |

Never share `.env`. Git ignores it.

### Set up email (free)

1. Turn on 2-Step Verification in the shop's Google account: https://myaccount.google.com/security
2. Make an app password: https://myaccount.google.com/apppasswords (16 letters, not the normal Gmail password)
3. Open `backend\.env` in Notepad. Fill in `GMAIL_ADDRESS=` and `GMAIL_APP_PASSWORD=`, and save.
4. Close the Zappr window and double-click `start.bat` again.
5. In **Settings**, click **Send a test email to myself**.

Emails go out with the shop's name, and a customer's reply goes to that shop: the address in **Settings > Email for customer replies**, or the email the owner registered with. Customers only type their email address, and it is optional. Emails can be sent only from the computer that runs Zappr, because every account on it shares this one Gmail.

### If a phone cannot open the QR form

The phone must be on the same Wi-Fi, and Windows must allow Python:

1. Open the Start menu, search **Allow an app through Windows Firewall** and open it.
2. Click **Change settings**, find every **python.exe**, and tick **Private** and **Public**.
3. Scan again. Untick them after the demo.

Some college Wi-Fi networks stop devices from reaching each other. A phone hotspot works instead: connect the laptop to it, then open the QR code again, because the address changes.

## Put it online

The `Dockerfile` builds the whole website. On [Render](https://render.com), make a new Web Service from this repository and choose the Free plan. Add `GEMINI_API_KEY`, `ADMIN_EMAIL` and `ADMIN_PASSWORD` as environment variables there, never in this repository.

On the live website anyone can open a demo shop, and each visitor gets a separate copy. The free plan sleeps when nobody uses it and erases the data when it restarts. It also blocks Gmail's sending ports, so emails only work when Zappr runs on your own computer.

## What our code does, and what AI does

| Part | How it works | File |
|---|---|---|
| Recovery score (0 to 100) | Our own weighted rules: interest 15, when they need it 15, can we solve it 15, recent enquiry 15, budget 10, stock and size 10, follow-up needed 10, details given 5, relationship 5. Unknown details get half the points | `backend/app/scoring.py` |
| Best next step | Our own rules, using the reason, the budget and the product list | `backend/app/actions.py` |
| Chance to buy % | scikit-learn Logistic Regression, trained on 3,000 synthetic enquiries | `backend/app/ml.py` |
| Writing and reading messages | Gemini, with our templates as a backup | `backend/app/ai.py` |
| Write all follow-ups | Our code finds everyone due today or tomorrow and Gemini writes 8 messages per request. One message covers every open product the customer asked about. Wrong names, scripts or prices are replaced by our template | `backend/app/followups.py` |
| WhatsApp all | Opens each customer's own WhatsApp chat with the message filled in, one click at a time. The owner presses send in WhatsApp. Sample customers have no number, so they can use a test number | `frontend/src/SendAll.jsx` |
| Email all | The owner checks the list and confirms once. Zappr then sends those exact messages from the shop's Gmail, 3 seconds apart and at most 100 in 24 hours | `backend/app/mailer.py` |

On 750 enquiries it had never seen, the model was 73.3% correct (AUC 0.81). Always guessing the most common answer gives 53.6%. The columns `reason_not_purchased`, `recovery_action` and `recovered` are never used for training, because they are only known after the customer decides.

## About the data

The model learned from 3,000 enquiries that we generated ourselves, so treat the percentage as a guide. The names are made up and no real customers are in this repository. The script and the meaning of each column are in `backend/data`.

## Privacy

- Every shop sees only its own customers, and the admin sees only counts.
- Phone numbers and email addresses are removed from a pasted message before Gemini reads it.
- The customer database stays on the computer that runs Zappr.

## How the parts connect

```
Browser (React) -> /api -> FastAPI -> rules + model -> SQLite (backend/zappr.db)
                                   -> Gemini (messages only)
                                   -> Gmail (emails the owner confirmed)
```

To work on the design with live changes, keep the backend running and run `npm run dev` inside `frontend`.
