# AI Validation Engine — v0

A rule-based SME validation and scoring API, built with Django REST
Framework. This is the v0 slice of the [Kóyà Consulting](.) AI
Validation Engine concept: **one sector (retail), one input (manual/CSV
revenue data), one output (a weighted viability score + plain-language
recommendation).**

It scores tertiary-sector SMEs across five signals — identity,
demand, cash-flow, operations, and risk — and produces an
`approve / monitor / pivot / decline` recommendation with a
human-readable explanation, the same structure defined in the AI
Validation Engine strategy paper and PRD.

> **Why rule-based, not ML?** v0 is deliberately a weighted scoring
> function, not a trained model — see "Roadmap" below for when/why
> that changes. This lets you ship something real in ~2 weeks and
> validate the *scoring logic* against actual SME outcomes before
> investing in ML.

---

## Stack

- **Backend:** Django 6 + Django REST Framework
- **Auth:** Token authentication (DRF) for the API, session auth for the
  server-rendered dashboard
- **Database:** SQLite by default (swap for Postgres in production — see
  Deployment)
- **Dashboard:** a minimal server-rendered page (no frontend framework
  needed for v0)

---

## Project layout

```
ai_validation_engine/
├── config/           # Django project settings, root urls
├── accounts/         # registration, login/logout, dashboard view
├── smes/             # SME + RevenueRecord models, API
├── scoring/          # the scoring engine (engine.py), ScoreResult model, API
├── templates/         # dashboard + login templates
├── requirements.txt
├── Procfile           # for Render/Railway/Heroku-style deployment
└── manage.py
```

The most important file is **`scoring/engine.py`** — it's pure Python
(no Django imports), fully unit-tested, and is where you'll iterate on
the scoring logic itself. `scoring/services.py` is the thin glue layer
that connects it to the database.

---

## Local setup

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env            # then edit DJANGO_SECRET_KEY

python manage.py migrate
python manage.py createsuperuser   # optional, for /admin/
python manage.py runserver
```

Visit:
- `http://127.0.0.1:8000/` — dashboard (requires login)
- `http://127.0.0.1:8000/login/` — login page
- `http://127.0.0.1:8000/admin/` — Django admin
- `http://127.0.0.1:8000/api/smes/` — browsable API root

---

## Running tests

```bash
python manage.py test
```

25 tests covering:
- **`scoring/tests.py`** — unit tests for every scoring function
  (identity, demand, cash-flow, ops, risk, total score, recommendation
  thresholds) with zero database dependency.
- **`smes/tests.py`** — API integration tests: registration, login,
  SME ownership scoping (one user can't see/score another's SMEs),
  revenue record creation, and the full score-generation flow.

---

## API reference

All endpoints except registration/login require an `Authorization: Token <token>` header.

### Auth

```
POST /api/auth/register/    { "username", "email", "password" }  -> { "token", "username" }
POST /api/auth/login/       { "username", "password" }           -> { "token" }
```

### SMEs

```
GET    /api/smes/                     list your SMEs (paginated)
POST   /api/smes/                     create an SME
GET    /api/smes/{id}/                retrieve one
PATCH  /api/smes/{id}/                update
DELETE /api/smes/{id}/                delete
```

SME fields: `business_name`, `owner_identity`, `sector`
(`retail`/`logistics`/`hospitality`/`other`), `address`, `cac_status`
(bool), `tax_id`, `staff_count`, `complaint_rate_pct`,
`fulfillment_speed_days`.

### Revenue records

```
GET  /api/smes/{id}/revenue/     list an SME's revenue records
POST /api/smes/{id}/revenue/     { "date", "amount", "source", "is_repeat_customer" }
```

### Scoring

```
POST /api/smes/{id}/score/           run the scoring engine now -> new ScoreResult
GET  /api/smes/{id}/score_history/   list all past scoring runs for this SME
```

### Example: full flow with curl

```bash
# Register
curl -X POST http://127.0.0.1:8000/api/auth/register/ \
  -d "username=ada&password=verysecurepass123&email=ada@example.com"

TOKEN="<paste token from response>"

# Create an SME
curl -X POST http://127.0.0.1:8000/api/smes/ \
  -H "Authorization: Token $TOKEN" \
  -d "business_name=Ada's Store&owner_identity=Ada Obi&sector=retail&address=Lagos&cac_status=true"

# Add a few months of revenue (replace 1 with the returned SME id)
curl -X POST http://127.0.0.1:8000/api/smes/1/revenue/ \
  -H "Authorization: Token $TOKEN" \
  -d "date=2026-05-15&amount=48000&source=pos&is_repeat_customer=true"
curl -X POST http://127.0.0.1:8000/api/smes/1/revenue/ \
  -H "Authorization: Token $TOKEN" \
  -d "date=2026-06-15&amount=52000&source=pos&is_repeat_customer=true"

# Run the scoring engine
curl -X POST http://127.0.0.1:8000/api/smes/1/score/ -H "Authorization: Token $TOKEN"
```

---

## How the scoring engine works

Weights match the AI Validation Engine PRD:

| Sub-score | Weight | v0 signal used |
|---|---|---|
| Identity & legitimacy | 15% | CAC status, business name, owner identity, address (presence check) |
| Demand strength | 20% | Transaction frequency + repeat-customer rate from revenue records |
| Cash-flow quality | 25% | Consistency (inverse coefficient of variation) of monthly revenue |
| Operational discipline | 20% | Complaint rate + fulfillment speed (optional fields; neutral default if absent) |
| Risk exposure | 20% | Revenue volatility + month-over-month trend |

Total score = weighted sum → mapped to a recommendation:

- **≥ 75** → approve
- **60–74** → monitor
- **40–59** → pivot
- **< 40** → decline

These thresholds are a starting point, not a finished model — the
"Refinement" phase of the roadmap is specifically about recalibrating
them against real pilot outcomes (see `generate_recommendation()` in
`scoring/engine.py` for where to adjust them).

---

## What's intentionally NOT in v0

Per the "shrink it to the smallest testable slice" approach:

- **No CSV bulk upload yet** — revenue records are added one at a time via
  the API. Bulk upload is a natural v1 addition once the schema is proven.
- **No live data connections** (POS APIs, bank feeds, CAC registry lookup)
  — all identity and revenue data is entered manually or scripted in.
- **No ML model** — see "Why rule-based, not ML?" above.
- **No lender/investor export reports** — `score_history` gives you the
  raw data; formatted PDF/CSV exports are a v1+ feature.
- **Quaternary sector** — v0 covers tertiary/retail only, per the pilot plan.

---

## Roadmap (where to go next)

1. **Pilot with 5–10 real SMEs** — manually enter their historical
   sales data, run scoring, and compare the output to your own judgment
   of the business. Adjust weights/thresholds in `scoring/engine.py`
   based on what you learn.
2. **CSV upload** for revenue records (Django has good CSV-parsing
   support; keep it in a new `smes/import.py` module, not the engine).
3. **Track real outcomes** (did the SME survive/grow/fail?) alongside
   each `ScoreResult` — this is the dataset you'd eventually train an
   actual ML model on.
4. **Only once you have outcome data**, consider replacing individual
   `compute_*_score()` functions with a trained model — the API layer
   (`scoring/services.py`) doesn't need to change, since it just calls
   `score_sme_data()`.

---

## Deployment (Render / Railway — free-tier friendly)

1. Push this repo to GitHub.
2. Create a new **Web Service** on Render (or Railway), pointing at the
   repo. Build command: `pip install -r requirements.txt && python
   manage.py collectstatic --noinput`. Start command is read from the
   `Procfile`.
3. Set environment variables: `DJANGO_SECRET_KEY` (generate a new one —
   don't reuse the dev default), `DJANGO_DEBUG=False`,
   `DJANGO_ALLOWED_HOSTS=<your-app>.onrender.com`.
4. For anything beyond a demo, switch `DATABASES` in `config/settings.py`
   from SQLite to the platform's managed Postgres (add `dj-database-url`
   and `psycopg2-binary` to `requirements.txt`, then read `DATABASE_URL`
   from the environment).
5. Run migrations on first deploy: `python manage.py migrate` (the
   `Procfile`'s `release` step does this automatically on Render).

---

## Credits

Built as the technical MVP for the **Kóyà Consulting AI Validation
Engine** — see the accompanying strategy paper, PRD, and pitch deck for
the full product and business context.
