# Cloudflare Pages Frontend Deployment

- **Root Directory:** `frontend`
- **Build Command:** `npm run build`
- **Build Output Directory:** `dist`
- **SPA Routing:** [`frontend/public/_redirects`](../../frontend/public/_redirects) (`/* /index.html 200`)
- **Environment Variable (Public):** `VITE_API_BASE_URL=https://<your-render-service>.onrender.com`

Never place `GEMINI_API_KEY`, `DATABASE_URL`, or `RESEND_API_KEY` in Cloudflare Pages environment variables.
