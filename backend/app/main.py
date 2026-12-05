from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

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

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

app.include_router(health_router)
app.include_router(intake_router)
app.include_router(grievances_router)
