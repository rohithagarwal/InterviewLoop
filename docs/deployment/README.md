# InterviewLoop Deployment Guide

| Component | Platform | Status |
| :--- | :--- | :--- |
| Source Code | GitHub | Prepared (`main` branch) |
| React / Vite Frontend | Cloudflare Pages | Prepared (`frontend/dist`, `_redirects`) |
| Python FastAPI Backend | Render Web Service | Prepared (`render.yaml`, `/health`) |
| Production Database | Neon PostgreSQL | Prepared (`psycopg[binary]`, `pool_pre_ping`) |
| Private File Storage | Cloudflare R2 | Prepared (`StorageService` R2 mode) |
| Candidate Email Delivery | Resend | Prepared (`ResendEmailProvider`) |

## Guides
- [GitHub Deployment](./GITHUB-DEPLOYMENT.md)
- [Render Backend Deployment](./RENDER-DEPLOYMENT.md)
- [Cloudflare Pages Deployment](./CLOUDFLARE-DEPLOYMENT.md)
- [Neon PostgreSQL](./NEON-DATABASE.md)
- [Cloudflare R2 Storage](./R2-STORAGE.md)
- [Resend Email Delivery](./RESEND-EMAIL.md)
- [Environment Variables](./ENVIRONMENT-VARIABLES.md)
- [CI/CD Pipeline](./CI-CD.md)
- [Pre-Launch Security Checklist](./SECURITY-CHECKLIST.md)
- [Troubleshooting](./TROUBLESHOOTING.md)
- [Rollback Guide](./ROLLBACK.md)
