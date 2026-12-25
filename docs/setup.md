# Setup Guide

## Prerequisites

- Python 3.11+ (tested on Python 3.12.10)
- Node.js 20+ and npm (tested on Node v24.21.0)

## Local Installation

```powershell
# Backend
cd C:\Users\rohit\OneDrive\Desktop\InterviewLoop\backend
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt

# Frontend
cd C:\Users\rohit\OneDrive\Desktop\InterviewLoop\frontend
npm install
```

## Database

On first startup, `backend/app/main.py` automatically creates SQLite tables at `database/interviewloop.db` and seeds 10 synthetic candidates, 3 interviewers, 2 jobs, availability windows, and sample interview records.

To switch to PostgreSQL later, set `DATABASE_URL=postgresql+psycopg://...` in `.env`.
