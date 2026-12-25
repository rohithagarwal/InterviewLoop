# Neon PostgreSQL Setup

1. Create a Neon project (PostgreSQL 16–18, free tier available) in the Neon Console or via Neon MCP.
2. Copy the pooled connection string into Render's `DATABASE_URL` environment variable.
3. [`backend/app/core/database.py`](../../backend/app/core/database.py) automatically normalizes `postgres://` / `postgresql://` to `postgresql+psycopg://` and enables `pool_pre_ping=True`.
4. Tables are created idempotently on FastAPI startup via `Base.metadata.create_all(bind=engine)`. Do **not** run `scripts/demo_seed.py` against production unless intentionally creating a synthetic demo environment.
