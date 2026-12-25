# InterviewLoop — Prototype-First Online Deployment Guide

This document describes the **prototype-first deployment** of InterviewLoop for mentor demonstration at Lumiq.

> **Important Security Notice:** Authentication is intentionally deferred for this prototype. Frontend-origin CORS (`CORS_ORIGINS=https://interviewloop.pages.dev`) restricts browser cross-origin requests **but is NOT authentication** and does not prevent direct HTTP/API calls (e.g., via `curl` or Postman). Use **synthetic demonstration data only** and do not upload real candidate PII.

---

## 1. Current Infrastructure & URLs

| Component | Platform | Plan / Cost | Current Status |
|---|---|---|---|
| **Source Code** | GitHub (`https://github.com/rohithagarwal/InterviewLoop`) | Free | **Published** (`main` branch) |
| **Database** | Neon PostgreSQL (`patient-sound-98895700`, Postgres 18) | Free (`$0/mo`) | **Provisioned & Verified** (29 tables created) |
| **Frontend** | Cloudflare Pages (`https://interviewloop.pages.dev`) | Free (`$0/mo`) | **Project Created** (needs GitHub connect + `VITE_API_BASE_URL` once Render URL is live) |
| **Backend API** | Render Web Service (`interviewloop-api` via `render.yaml`) | Free (`$0/mo`) | **Prepared** (`plan: free` in `render.yaml`; connect in Render Dashboard) |
| **Object Storage** | Cloudflare R2 (private bucket) | Free tier (10 GB/mo) | **Prepared** (`boto3` S3 client ready; requires enabling R2 in Cloudflare Dashboard) |
| **Email Delivery** | Resend (`ResendEmailProvider`) | Free tier | **Disabled by default** (`EMAIL_PROVIDER=""` -> draft-only mode so no real emails are sent) |

### Free-Tier Limitations
- **Render Free Web Service (`plan: free`)**: Spins down after 15 minutes of inactivity; the first request after idle takes ~30–50 seconds (cold start). Upgrade to Render Starter (`$7/month`) if always-on responsiveness is needed.
- **Render Ephemeral Disk (`STORAGE_BACKEND=local`)**: Uploaded audio recordings on Render's free tier are stored on ephemeral container disk and reset on redeploy until Cloudflare R2 is enabled.

---

## 2. Feature Classification (Honest Prototype Accounting)

### Working Features (Verified)
- **AI Coordinator (`Ctrl + K`)**: Live Gemini (`gemini-3.5-flash-lite`) intent detection, entity extraction, multi-turn context resolution, and deterministic Local Demo Provider fallback.
- **Workflow Orchestrator & Skills**: Skill registry, workflow state transitions, and execution tracing (`agent_execution_traces`, `workflow_executions`).
- **MCP Tool Layer**: Official `mcp` SDK server with 15 registered tools and strict read-only vs write-capable permission boundaries.
- **Candidate Discovery & Scheduling**: Deterministic slot calculation, conflict detection, and human-in-the-loop approval before booking confirmation.
- **Interview Preparation (RAG)**: Multi-stage Planner → Researcher → Evaluator → Report Generator pipeline grounded in local reference documents.
- **Guardrails & Fairness**: Prompt-injection wrapping for untrusted transcripts/RAG docs, hiring-fairness blocks against autonomous candidate rejection, approval replay protection, upload signature checks, and sliding-window rate limiting.
- **Mentor Demo Mode**: Idempotent synthetic data seeding (`5` jobs, `12` candidates, `6` interviewers, `24` availability slots, `6` interviews, `3` reference docs) and demo reset with confirmation.
- **Candidate Email Assistant (Chatbot-First)**: Multi-turn email drafting, inline editing, and explicit approval inside the AI Coordinator drawer.

### Simulated / Local-Only Features
- **Meeting Bots (Zoom / Google Meet / Teams)**: Provider interface, lifecycle tracking, and HMAC webhook verification are implemented; live bot joining requires external provider credentials (e.g., Recall.ai).
- **MCP Transport**: Uses the official MCP SDK, but tool handlers are invoked **in-process** rather than over a separate stdio/SSE transport process.
- **RAG Retrieval**: Uses local keyword-based retrieval over stored reference documents, not vector embeddings.
- **Interview Integrity**: Records browser-observable advisory events only; not guaranteed proctoring.
- **Email Sending**: Configured in draft-only mode (`EMAIL_PROVIDER=""`) for the prototype so no real candidate emails are sent.

### Deferred Features (Not Implemented for Prototype)
- User login, registration, password management
- JWT / OAuth2 / SSO authentication
- Multi-user accounts and organization/tenant isolation
- Production role-based access control across all REST endpoints

### Known Limitations
- **Single-workspace model**: Anyone with the backend URL can call REST endpoints directly; CORS only restricts browser origins.
- **SQLite vs Neon**: Local dev uses `database/interviewloop.db`; online Render backend uses Neon PostgreSQL (`DATABASE_URL`). Never copy local test/personal data into production.

### Production Requirements (Before Real Recruiting Use)
1. Implement JWT/SSO authentication (e.g., Auth0, Clerk, or Neon Auth) and enforce per-user/org authorization on every REST and WebSocket route.
2. Enable Cloudflare R2 in the Cloudflare Dashboard and switch `STORAGE_BACKEND=r2` for durable private audio storage.
3. Upgrade Render to Starter (`$7/month`) or higher to eliminate cold starts.
4. Configure Resend with a verified sender domain for real candidate notifications.
5. Add Alembic migrations for schema evolution instead of relying solely on `create_all`.

---

## 3. Quick Steps to Finish Going Live (Free Tier)

1. **Deploy Backend on Render (`$0/mo` Free Tier)**:
   - Open [Render Dashboard](https://dashboard.render.com) → **New +** → **Blueprint** → select `rohithagarwal/InterviewLoop`.
   - Set the two secret environment variables:
     - `DATABASE_URL` = your Neon `neondb` connection string (from [Neon Console](https://console.neon.tech), project `patient-sound-98895700`).
     - `GEMINI_API_KEY` = your Gemini API key.
   - Click **Apply** and copy your Render URL (e.g., `https://interviewloop-api.onrender.com`).
   - Verify `GET https://<your-render-url>/health` returns `{"status":"ok","database":"connected"}`.
   - Seed synthetic demo data from the **Mentor Demo Mode** page in the UI (or `POST /api/demo/seed`).

2. **Connect Frontend on Cloudflare Pages (`$0/mo` Free Tier)**:
   - Open [Cloudflare Dashboard](https://dash.cloudflare.com) → **Workers & Pages** → select **`interviewloop`**.
   - Connect GitHub repo `rohithagarwal/InterviewLoop` (branch `main`, root directory `frontend`, build command `npm run build`, output directory `dist`).
   - Under **Settings → Environment variables (Production)**, add:
     - `VITE_API_BASE_URL` = `https://<your-render-url>` (no trailing slash).
   - Trigger a deployment and open `https://interviewloop.pages.dev`.
