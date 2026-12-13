# OreConnect

AI- and IoT-powered mineral analysis, verification and trading platform, built from the OreConnect SRS
(FR-1 to FR-7, 29 sub-requirements).

| Part | Tech | Folder |
|---|---|---|
| Web client | React 18 + Vite | `frontend/` |
| API | Python 3.13, FastAPI, SQLAlchemy | `backend/app/` |
| Database | PostgreSQL 17 (installed in `D:\PostgreSQL`) | |
| AI | scikit-learn Random Forest + Isolation Forest | `backend/app/ai/` |
| IoT | HTTP ingest + MQTT subscriber (paho) | `backend/app/iot/` |
| Tests | Pytest, every test tagged `@pytest.mark.fr("FR-x.y")` | `backend/tests/` |

## Open in VS Code
1. Open VS Code → **File → Open Folder…** → choose `E:\STT ass`.
   Or from a terminal: `code "E:\STT ass"`
2. Install the recommended extension **Python** (Microsoft) if VS Code asks.
3. When asked for an interpreter, pick `backend\.venv\Scripts\python.exe` (already set in `.vscode/settings.json`).

## Run (easiest: VS Code tasks)
Press **Ctrl+Shift+P → Tasks: Run Task** and choose:
- **Run OreConnect**: starts PostgreSQL, the API (port 8000) and the web app (port 5173).
- **Run tests**: runs the Pytest suite.

Then open http://localhost:5173. API docs (Swagger): http://localhost:8000/docs

## Run (manually, 3 terminals)
```powershell
# 1. Database (needed after every restart of the PC)
powershell -ExecutionPolicy Bypass -File "E:\STT ass\scripts\start-db.ps1"

# 2. API
cd "E:\STT ass\backend"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000

# 3. Web app
cd "E:\STT ass\frontend"
npm run dev
```

## Accounts
Demo logins (one per role) are created by `python -m app.seed`. Their emails are in `backend/app/seed.py`;
the password is `DEMO_PASSWORD` in `backend/.env`. The administrator is `BOOTSTRAP_ADMIN_EMAIL` /
`BOOTSTRAP_ADMIN_PASSWORD` in the same file. New users can sign up and wait for Administrator approval.

## Tests
```powershell
cd "E:\STT ass\backend"
.\.venv\Scripts\python.exe -m pytest -v                 # all
.\.venv\Scripts\python.exe -m pytest -v -k fr6           # one module
```
Tests use the separate `oreconnect_test` database (`TEST_DATABASE_URL`), never the main one.
Sample XRF files for manual/usability testing: `samples/xrf_cassiterite.csv` (valid), `samples/xrf_invalid.csv`.

## Requirement map
| FR | Where |
|---|---|
| FR-1 users, roles, approval, dashboard | `routers/auth.py`, `routers/public.py`, `security.py` |
| FR-2 samples, unique ID, status | `routers/lab.py` |
| FR-3 XRF manual/import/validation | `services/xrf.py`, `routers/lab.py` |
| FR-4 AI suggestion, confidence, flags, label | `ai/classifier.py` |
| FR-5 devices, MQTT/file ingest, rejection | `routers/devices.py`, `iot/gateway.py` |
| FR-6 review, reject comment, QR/PDF, public verify | `routers/lab.py`, `services/reports.py`, `routers/public.py` |
| FR-7 listings, publish rule, search, report, enquiry | `routers/market.py` |

## Notes
- **AI training data**: until the partner lab supplies labelled XRF results (SRS 2.7), the classifier trains on
  synthetic samples from published composition ranges. Swap `generate_training_data()` for real data.
- **MQTT**: set `MQTT_ENABLED=true` and run a broker (Eclipse Mosquitto) to receive live instrument data.
  Topic `oreconnect/devices/<device_id>/results`, JSON `{device_key, sample_code, measurements:[...]}`.
  Instruments can also POST to `/api/iot/ingest` or `/api/iot/ingest-file` with `X-Device-Id` / `X-Device-Key`.
- Tables are created on start-up; add Alembic migrations before changing the schema on a live database.
