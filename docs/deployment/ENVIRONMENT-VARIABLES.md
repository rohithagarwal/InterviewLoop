# Environment Variables

See [`.env.example`](../../.env.example) for safe placeholders.

| Variable | Scope | Required in Prod | Description |
| :--- | :--- | :--- | :--- |
| `DATABASE_URL` | Backend (Render) | Yes | Neon PostgreSQL connection string |
| `CORS_ORIGINS` | Backend (Render) | Yes | Comma-separated Cloudflare Pages origin(s) |
| `LLM_PROVIDER` | Backend (Render) | Yes | `gemini` or `local` |
| `GEMINI_API_KEY` | Backend (Render) | If `gemini` | Google AI Studio / Gemini key |
| `GEMINI_MODEL` | Backend (Render) | Optional | Defaults to `gemini-3.5-flash-lite` |
| `STORAGE_BACKEND` | Backend (Render) | Yes | `r2` (prod) or `local` (dev) |
| `R2_ENDPOINT_URL`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET_NAME` | Backend (Render) | If `r2` | Private Cloudflare R2 bucket credentials |
| `EMAIL_PROVIDER`, `RESEND_API_KEY`, `RESEND_FROM` | Backend (Render) | If sending | Resend delivery credentials |
| `VITE_API_BASE_URL` | Frontend (CF Pages) | Yes | Public Render backend URL (`https://...onrender.com`) |
