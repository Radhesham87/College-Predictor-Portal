# 🎓 College Predictor Portal

A full-stack web app that predicts eligible **medical colleges** from previous-year
NEET / Maharashtra CAP cutoff data and generates a professional **PDF report**.

Built with **FastAPI + Pandas + ReportLab** on the backend and a self-contained
**Tailwind single-page frontend** — no Node build step, so it runs and deploys with
a single command.

---

## ✨ Features (working, out of the box)

| Area | What's included |
|------|-----------------|
| **Prediction engine** | Reads the real `.xlsx` cutoff sheet with Pandas. Search by **NEET Score**, **All India Rank (AIR)** or **State Merit List (SML)**. Filters by category, gender, degree and college type. |
| **Classification** | Every college is labelled **Safe / Target / Dream** using an admin-configurable match window (safe margin + dream buffer). |
| **Auth** | JWT authentication, `user` / `admin` roles, bcrypt-hashed passwords. Separate **User Login** and **Admin Login** entry points. |
| **Admin-approval security** | New registrations are **pending** until an admin approves them; unapproved users cannot log in. Admins land on the Admin page, approved users land on the Predict page. |
| **PDF report** | Landscape ReportLab report with a summary block, colour-coded chances, watermark, and page footer. |
| **Admin panel** | Approve/revoke/deactivate/delete users, view analytics, edit prediction settings, and **upload a new `.xlsx`** (validated, with automatic rollback on a bad file). |
| **History** | Each user's past predictions are stored and viewable. |
| **Deploy-ready** | `Dockerfile`, `docker-compose.yml`, `render.yaml`, `Procfile`, `.env.example`. |

### Data
The bundled dataset `data/All_Medical_College_Last_Cutoff.xlsx` has
**10,375 rows across 422 colleges** with columns:
`College Code, College Name, College Status, Degree, Quota-Gender, NEET Score, AIR, SML, Category`.

---

## 🚀 Run locally (fastest path)

```bash
# 1. clone / unzip, then from the project root:
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 2. (optional) configure secrets
cp .env.example .env               # edit SECRET_KEY / admin creds

# 3. run
uvicorn app.main:app --reload
```

Open **http://localhost:8000**

- **Interactive API docs:** http://localhost:8000/docs (Swagger, auto-generated)
- **Default admin login:** `admin@example.com` / `admin123`  *(change in `.env`)*

---

## 🐳 Run with Docker

```bash
docker compose up --build
```
App is served on **http://localhost:8000**. The `data/` folder is mounted, so
uploaded cutoff files persist.

To use PostgreSQL instead of SQLite, uncomment the `db:` block in
`docker-compose.yml` and set `DATABASE_URL=postgresql://predictor:predictor@db:5432/predictor`.

---

## ☁️ Deploy to Render (free tier)

1. Push this repo to GitHub (see below).
2. On [render.com](https://render.com) → **New → Blueprint** → connect your repo.
   Render reads `render.yaml` and provisions the web service automatically.
3. It generates a `SECRET_KEY` for you. **Change `ADMIN_PASSWORD`** in the
   Render dashboard → Environment before going live.
4. First boot creates the admin account and loads the bundled dataset.

> The free plan uses SQLite on the app's local disk. For persistence across
> deploys, add a Render PostgreSQL instance and set `DATABASE_URL`.

---

## 📤 Push to GitHub

```bash
git init
git add .
git commit -m "College Predictor Portal - FastAPI + prediction engine + PDF"
git branch -M main
git remote add origin https://github.com/<your-username>/college-predictor-portal.git
git push -u origin main
```

`.gitignore` already excludes `*.db`, `.env`, `__pycache__/`, and `.bak` backups.

---

## 🧠 How prediction works

For each candidate seat row that matches your category + gender (OPEN seats are
always included):

- **Score mode:** `margin = your_score − closing_score`
- **Rank mode (AIR/SML):** `margin = closing_rank − your_rank`

Then:

| Condition | Label |
|-----------|-------|
| `margin ≥ safe_margin` | 🟢 **Safe** |
| `0 ≤ margin < safe_margin` | 🟡 **Target** |
| `−dream_buffer ≤ margin < 0` | 🔴 **Dream** |
| `margin < −dream_buffer` | *excluded* |

`safe_margin` and `dream_buffer` are editable in the Admin panel and default to
25 and 15 (`DEFAULT_SAFE_MARGIN` / `DEFAULT_DREAM_BUFFER` in `.env`).

---

## 📁 Project structure

```
college-predictor-portal/
├── app/
│   ├── main.py              # FastAPI app, startup seeding, static mount
│   ├── config.py            # env-driven settings
│   ├── db.py                # SQLAlchemy models (User, Prediction, Setting)
│   ├── auth.py              # JWT + bcrypt + role guards
│   ├── predictor.py         # Pandas prediction engine (loads the xlsx)
│   ├── pdf.py               # ReportLab report generator
│   ├── schemas.py           # Pydantic request/response models
│   ├── routers/
│   │   ├── auth_router.py    # register / login / me
│   │   ├── predict_router.py # facets / predict / pdf / history
│   │   └── admin_router.py   # users / settings / xlsx upload / stats
│   └── static/index.html    # Tailwind single-page frontend
├── data/All_Medical_College_Last_Cutoff.xlsx
├── requirements.txt
├── Dockerfile / docker-compose.yml / render.yaml / Procfile
├── .env.example / .gitignore
└── README.md
```

---

## 🔌 API reference (summary)

| Method | Endpoint | Auth | Purpose |
|--------|----------|------|---------|
| POST | `/api/auth/register` | – | Create account (pending approval) |
| POST | `/api/auth/login` | – | Get JWT |
| GET  | `/api/facets` | – | Dropdown options + dataset stats |
| POST | `/api/predict` | user | Run prediction |
| POST | `/api/predict/pdf` | user | Download PDF report |
| GET  | `/api/history` | user | Past predictions |
| GET  | `/api/admin/stats` | admin | Dashboard analytics |
| GET  | `/api/admin/users` | admin | List users |
| POST | `/api/admin/users/{id}/approve` | admin | Approve/revoke |
| POST | `/api/admin/users/{id}/active` | admin | Activate/deactivate |
| DELETE | `/api/admin/users/{id}` | admin | Delete user |
| GET/POST | `/api/admin/settings` | admin | Read/update match window |
| POST | `/api/admin/upload-cutoff` | admin | Replace dataset (validated) |

Full interactive spec at `/docs`.

---

## 🛣️ Not included yet (roadmap)

The original spec is very large. This build ships the **core, working end-to-end
flow**. The following are deliberately left as future work rather than stubbed:
email/SMS OTP, Redis caching, live chat, feedback module, QR verification page,
per-branch/state analytics charts, and a separate React/Next.js SPA. The current
architecture (clean routers + a real engine) is ready to extend into any of these.

---

*Built for the College Predictor Portal project.*
