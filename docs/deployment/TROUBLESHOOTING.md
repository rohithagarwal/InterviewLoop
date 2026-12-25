# Deployment Troubleshooting

- **CORS blocked on Cloudflare Pages:** Ensure `CORS_ORIGINS` in Render includes the exact `https://<project>.pages.dev` URL (no trailing slash).
- **Render `/health` fails:** Check `DATABASE_URL` in Render; ensure Neon project is active and `psycopg[binary]` is installed.
- **SPA 404 on nested route refresh:** Verify `frontend/public/_redirects` was copied to `frontend/dist/_redirects`.
