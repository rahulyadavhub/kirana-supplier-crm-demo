# Kirana Supplier CRM — Full Stack Demo

A shop-owner friendly **Supplier & Payment Management System** for small retailers (kirana wala), with a Hinglish AI assistant bot.

**Stack:** Python (Flask) + SQLite + Vanilla JS · Simple B&W UI · Hinglish bot

---

## Quick Start

```bash
pip install -r requirements.txt
python3 dev-server.py
```

Runs:
- **Frontend:** http://localhost:8000
- **Backend:** http://localhost:5000 (Flask API)
- Hot reload + debug mode enabled

Run servers individually if needed: `python3 -m http.server 8000` (frontend) / `python3 app.py` (backend).

---

## Project Structure

```
├── index.html        # Main UI (kirana dashboard)
├── app.py            # Flask backend + API endpoints
├── dev-server.py     # Dev server (hot reload)
├── run.py            # Production entry point
├── api-client.js     # Frontend API wrapper
├── requirements.txt
├── .env              # Config (see .env.example)
└── kirana.db         # SQLite DB (auto-created)
```

---

## API Endpoints

| Method | Route | Purpose |
|--------|-------|---------|
| GET  | `/health` | Health check |
| POST | `/api/frontdesk` | Submit front-desk request |
| POST | `/api/bot` | Hinglish AI bot query |
| GET  | `/api/suppliers` | List all suppliers |
| POST | `/api/payments` | Record a payment |
| GET  | `/api/dashboard` | Dashboard stats |

**Example — bot query:**
```bash
POST /api/bot
{"query": "rajesh ka bill kitna hai"}
→ {"reply": "Rajesh & Sons ka udhaar ₹45200 hai, due date 2026-04-06 hai."}
```

---

## Database

- **suppliers** — `id, name, description, outstanding, due_date, contact_phone, created_at`
- **front_desk** — `id, name, phone, issue, notes, status, created_at`
- **payments** — `id, supplier_id, amount, payment_method, reference, created_at`

---

## Features

**For shop owners:** simple B&W UI, Hinglish language, easy bill tracking, one-click payments.

**For developers:** RESTful API, normalized SQLite schema, hot reload, request logging, debug mode, CORS, env-based config.

---

## Bot Examples

- `"total baki kitna hai"` → "Total 5 suppliers se baki ₹176500 hai."
- `"jaldi kisko payment deni hai"` → "Sabse jaldi due: Kumar Wholesale (2026-03-30)..."

---

## Authors

- **(Rahul Yadav)** — [@rahulyadavhub](https://github.com/rahulyadavhub).
- **Bhumi Sharma** — [@bhumisharma-fin](https://github.com/bhumisharma-fin) (co-author)

---

## License
MIT — demo project for kirana store CRM.
