# CI/CD Pipeline

- **GitHub Actions** ([`.github/workflows/ci.yml`](../../.github/workflows/ci.yml)): Runs `pytest -v`, `pip check`, `tsc`, and `vite build` on every push/PR to `main`.
- **Render**: Auto-deploys `backend/` from `main` on GitHub push using `render.yaml`.
- **Cloudflare Pages**: Auto-deploys `frontend/dist` from `main` on GitHub push.
