# InterviewLoop — Technology Stack

Every technology and version below is verified from [`backend/requirements.txt`](file:///C:/Users/rohit/OneDrive/Desktop/InterviewLoop/backend/requirements.txt) and [`frontend/package.json`](file:///C:/Users/rohit/OneDrive/Desktop/InterviewLoop/frontend/package.json).

| Layer | Technology | Version (Manifest) | Purpose & Where Used | Why Appropriate |
|---|---|---|---|---|
| **Frontend UI** | React + TypeScript | `react ^18.3.1`, `typescript ^5.7.2` | 11 workspace pages & `AssistantDrawer` (`frontend/src/`) | Strongly typed component model for complex forms, timelines, and chat previews. |
| **Frontend Build & CSS** | Vite + Tailwind CSS + Lucide | `vite ^6.0.5`, `tailwindcss ^3.4.17`, `lucide-react ^0.468.0` | Fast bundling, restrained design tokens, clean icons | Minimal bundle size (`~283 kB` JS) with zero heavy UI framework bloat. |
| **Backend API** | FastAPI + Uvicorn | `fastapi >=0.135.0`, `uvicorn[standard] >=0.34.0` | 68 REST + WebSocket routes (`backend/app/api/`) | Async-ready, automatic OpenAPI docs, native Pydantic validation. |
| **Data Validation** | Pydantic + pydantic-settings | `pydantic >=2.10.0`, `pydantic-settings >=2.7.1` | Intent schemas, MCP schemas, `.env` config | Enforces strict structured outputs from both Gemini and MCP tools. |
| **ORM & Database** | SQLAlchemy + psycopg3 | `sqlalchemy >=2.0.36`, `psycopg[binary] >=3.2.0` | 29 relational/JSON tables across SQLite & Neon Postgres 18 | Single codebase runs locally on SQLite and online on Neon PostgreSQL. |
| **LLM SDK** | Google GenAI SDK | `google-genai >=1.0.0` | `GeminiLLMProvider` (`gemini-3.5-flash-lite`) | Official SDK supporting structured JSON schema output (`response_schema`). |
| **Tool Protocol** | Official MCP Python SDK | `mcp >=1.0.0` | `MCPServer("InterviewLoop-ReadOnly-MCP")` (`mcp/server.py`) | Standardized tool schemas and clean separation between AI and DB. |
| **Object Storage (Ready)** | boto3 | `boto3 >=1.35.0` | `StorageService` for Cloudflare R2 S3 presigned URLs | Industry-standard S3 client when `STORAGE_BACKEND=r2` is enabled. |
| **Testing & HTTP** | pytest + httpx + pypdf | `pytest >=8.3.4`, `httpx >=0.28.1`, `pypdf >=5.1.0` | 42 automated backend tests, PDF upload parsing | Fast isolated FastAPI `TestClient` suite without external dependencies. |
