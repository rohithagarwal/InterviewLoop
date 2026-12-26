from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.meeting_routes import router as meeting_router
from app.api.routes import router
from app.core.config import settings
from app.core.database import Base, check_database_ready, engine
from app.models import email as _email_models  # noqa: F401
from app.models import guardrail as _guardrail_models  # noqa: F401
from app.models import meeting as _meeting_models  # noqa: F401
from app.ai.skills.registry_init import register_all_skills


@asynccontextmanager
async def lifespan(_app: FastAPI):
    register_all_skills()
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title=settings.app_name,
    description="InterviewLoop — Free AI Interview Coordination & Intelligence Platform",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)
app.include_router(meeting_router)


@app.get("/health")
def root_health():
    db_ok = check_database_ready()
    return {
        "status": "ok" if db_ok else "degraded",
        "service": settings.app_name,
        "database": "connected" if db_ok else "unavailable",
    }
