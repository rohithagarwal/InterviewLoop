# Render Backend Deployment

InterviewLoop includes [`render.yaml`](../../render.yaml) at the repository root.

- **Service Type:** Web Service (Python 3.12)
- **Root Directory:** `backend`
- **Build Command:** `pip install -r requirements.txt`
- **Start Command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- **Health Check Path:** `/health` (verifies FastAPI + `SELECT 1` database readiness)
- **Plan:** Starter (\$7/month) for always-on demonstration without cold-start sleep.

Configure all `sync: false` secrets (`DATABASE_URL`, `GEMINI_API_KEY`, `CORS_ORIGINS`, `R2_*`, `RESEND_*`) in the Render Dashboard.
