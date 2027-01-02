# InterviewLoop — Deployment Architecture

InterviewLoop is deployed online using a **$0/month free-tier prototype stack** with strict separation between public frontend configuration and backend-only secrets.

## 1. Deployment Diagram

```mermaid
flowchart LR
    DEV["Developer / GitHub\n(rohithagarwal/InterviewLoop, main)"] -->|GitHub Connect + Auto Build| CF["Cloudflare Pages\nhttps://interviewloop.pages.dev\n(React + Vite dist/)"]
    DEV -->|Manual / Blueprint Deploy| RN["Render Web Service (Free)\nhttps://interviewloop-api.onrender.com\n(FastAPI + Uvicorn)"]
    CF -->|HTTPS + CORS_ORIGINS| RN
    RN -->|psycopg3 + SSL| NEON[("Neon PostgreSQL 18\npatient-sound-98895700\n29 Tables")]
    RN -->|google-genai SDK| GEM["Google Gemini API\n(gemini-3.5-flash-lite)"]
```

## 2. Environment Separation & Configuration

| Component | Host & URL | Key Config / Secrets |
|---|---|---|
| **Frontend** | Cloudflare Pages (`https://interviewloop.pages.dev`) | Root `frontend/`, build `npm run build`, output `dist/`, public env `VITE_API_BASE_URL=https://interviewloop-api.onrender.com`, `NODE_VERSION=22`. Zero secrets in frontend. |
| **Backend** | Render Free (`https://interviewloop-api.onrender.com`) | Blueprint [`render.yaml`](file:///C:/Users/rohit/OneDrive/Desktop/InterviewLoop/render.yaml): `rootDir: backend`, `uvicorn app.main:app --host 0.0.0.0 --port $PORT`, `healthCheckPath: /health`. Secrets (`DATABASE_URL`, `GEMINI_API_KEY`) stored only in Render env vars. |
| **Database** | Neon PostgreSQL 18 (`aws-us-west-2`, `neondb`) | Local dev uses SQLite (`database/interviewloop.db`); Render uses Neon `DATABASE_URL` (`postgresql+psycopg://`). |
| **Storage & Email** | Local Disk / Draft-Only | `STORAGE_BACKEND=local` (R2 `boto3` ready once R2 is enabled in Cloudflare Dashboard); `EMAIL_PROVIDER=""` (draft-only mode; `ResendEmailProvider` ready). |

## 3. Prototype Deployment Limitations

- **Render Free-Tier Cold Starts**: Sleeps after 15 minutes of inactivity (~30–50s cold start on first request).
- **Ephemeral Local Disk**: Uploaded audio recordings on Render's free container reset on redeploy until Cloudflare R2 is enabled.
- **CI Pipeline**: [`.github/workflows/ci.yml`](file:///C:/Users/rohit/OneDrive/Desktop/InterviewLoop/.github/workflows/ci.yml) runs `pytest -v`, `pip check`, and `npm run build` on pushes/PRs to `main`.
