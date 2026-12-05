from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.admin import router as admin_router
from app.api.analytics import router as analytics_router
from app.api.dedup import router as dedup_router
from app.api.eval import router as eval_router
from app.api.grievances import router as grievances_router
from app.api.health import router as health_router
from app.api.intake import router as intake_router
from app.core.config import get_settings

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Structured AI for Natural-language Knowledge Extraction & Triage",
)

cors_origins = list(
    {
        settings.frontend_origin,
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    }
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

app.include_router(health_router)
app.include_router(intake_router)
app.include_router(grievances_router)
app.include_router(dedup_router)
app.include_router(analytics_router)
app.include_router(admin_router)
app.include_router(eval_router)
