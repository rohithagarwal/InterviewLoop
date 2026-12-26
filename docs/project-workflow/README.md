# InterviewLoop — Complete Project Workflow & Architecture Documentation

This directory contains the mentor-ready technical architecture and workflow documentation for **InterviewLoop** (`C:\Users\rohit\OneDrive\Desktop\InterviewLoop`), based directly on the implemented source code and live prototype deployment.

## Deliverables

- **[INTERVIEWLOOP-COMPLETE-WORKFLOW.pdf](./INTERVIEWLOOP-COMPLETE-WORKFLOW.pdf)** — Primary comprehensive architecture & workflow PDF (also copied to `InterviewLoop-Complete-Workflow.pdf` at the repository root).
- **[ARCHITECTURE.md](./ARCHITECTURE.md)** — System architecture, component responsibilities, MCP in-process vs separate transport distinction, database schema, and cloud deployment topology.
- **[WORKFLOW-DIAGRAMS.md](./WORKFLOW-DIAGRAMS.md)** — Mermaid diagrams for the system architecture, AI Coordinator sequence, scheduling approval flow, 4-stage research pipeline, guardrail pipeline, and ER diagram.
- **[IMPLEMENTATION-REFERENCE.md](./IMPLEMENTATION-REFERENCE.md)** — Exact module, class, function, MCP tool, skill, and database table reference verified against the codebase.

## Live Prototype URLs

- **GitHub**: https://github.com/rohithagarwal/InterviewLoop
- **Frontend (Cloudflare Pages)**: https://interviewloop.pages.dev
- **Backend (Render FastAPI)**: https://interviewloop-api.onrender.com
- **Health Check**: https://interviewloop-api.onrender.com/health

> **Prototype Notice**: InterviewLoop is currently deployed as a **synthetic-data-only AI engineering prototype**. Multi-user authentication (JWT/SSO) is deferred, and `CORS_ORIGINS` restricts browser origins rather than acting as API authentication.
