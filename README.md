# InterviewLoop — AI Interview Coordination & Intelligence Platform

InterviewLoop is a **100% free, local-first AI interview operations platform** designed for recruiters, interviewers, and candidates.

## Core Capabilities

1. **Interview Scheduling & Coordination** — Deterministic slot matching, interviewer specialisation scoring, double-booking prevention, recruiter approval gates, rescheduling, and cancellations.
2. **AI Interview Preparation** — 4-stage Research Agent workflow (`Planner -> Researcher -> Evaluator -> Report Generator`) producing structured, editable, Markdown-exportable interview guides grounded in actual job descriptions and internal reference material.
3. **Interview Copilot** — Live interview session workspace with guide checklist, timer, structured notes, AI follow-up question probes, and consent-based transcript upload (`.txt`, `.md`, `.pdf`, or pasted text).
4. **Interview Summarisation & Feedback** — Transcript-grounded summaries, technical observations, areas requiring deeper assessment, and editable feedback drafts requiring human review before finalisation.
5. **Interview Integrity Mode** — Transparent, consent-first browser event logging (fullscreen exits, tab visibility changes, window focus changes, clipboard events) with human-reviewable reports. Zero hidden keylogging or biometric surveillance.
6. **Agentic AI Assistant** — Natural-language coordinator with `IntentDetector -> IntentValidator -> SkillSelector -> SkillExecutor -> MCP Tools` and multi-turn conversational context.

## Quick Start (Windows PowerShell)

### 1. Start the Backend (FastAPI + SQLite)

```powershell
cd C:\Users\rohit\OneDrive\Desktop\InterviewLoop\backend
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

### 2. Start the Frontend (React + Vite + Tailwind)

```powershell
cd C:\Users\rohit\OneDrive\Desktop\InterviewLoop\frontend
npm run dev
```

Or run the convenience script from the project root:

```powershell
cd C:\Users\rohit\OneDrive\Desktop\InterviewLoop
.\scripts\start-dev.ps1
```

Then open **http://localhost:5173** in your browser.

## Optional Gemini AI Configuration

InterviewLoop works completely **offline and free** using built-in deterministic intelligence. To optionally enable Gemini for enhanced guide generation, summarisation, and follow-up probes:

1. Copy `.env.example` to `.env` in `C:\Users\rohit\OneDrive\Desktop\InterviewLoop`.
2. Set `LLM_PROVIDER=gemini` and provide your `GEMINI_API_KEY`.

## Demo Data Seeding & Reset (Mentor Demonstration)

The application starts with an empty database by default. To populate or reset the synthetic demonstration dataset (5 jobs, 12 candidates, 6 interviewers, 24 availability windows, 6 interviews, transcripts, feedback, integrity events, and RAG reference documents):

```powershell
cd C:\Users\rohit\OneDrive\Desktop\InterviewLoop
.\backend\.venv\Scripts\python.exe .\scripts\demo_seed.py seed
```

To reset the database back to an empty workspace:

```powershell
.\backend\.venv\Scripts\python.exe .\scripts\demo_seed.py reset
```

You can also seed and reset directly from the **Mentor Demo Mode** tab in the UI.

## Running Tests

```powershell
cd C:\Users\rohit\OneDrive\Desktop\InterviewLoop\backend
.\.venv\Scripts\pytest.exe -v
```

## Documentation

- [**AI Engineering Showcase (Mentor Guide)**](docs/ai-engineering-showcase/README.md)
  - [System Architecture](docs/ai-engineering-showcase/ARCHITECTURE.md)
  - [AI Engineering Concepts](docs/ai-engineering-showcase/AI-CONCEPTS.md)
  - [File-by-File Code Walkthrough](docs/ai-engineering-showcase/CODE-WALKTHROUGH.md)
- [Architecture](docs/architecture.md)
- [Workflows](docs/workflows.md)
- [Setup Guide](docs/setup.md)
- [Privacy & Security](docs/privacy-and-security.md)
