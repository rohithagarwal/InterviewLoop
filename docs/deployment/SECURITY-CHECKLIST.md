# Pre-Launch Security Checklist

- [ ] **Authentication Gap (CRITICAL for Public Launch):** InterviewLoop currently uses a single-workspace role model without multi-user JWT/SSO authentication on REST endpoints. Deploy only to a restricted/private staging environment (e.g. Cloudflare Access in front of Pages) until user authentication is added.
- [x] `.env`, `*.db`, `database/recordings/`, `.venv/`, `node_modules/` excluded in `.gitignore`.
- [x] `CORS_ORIGINS` restricted to exact frontend origin in production.
- [x] Prompt injection, hiring fairness, HITL approval hashes, upload signatures, and rate limits enforced.
- [x] Private R2 bucket configured (no public recording URLs).
