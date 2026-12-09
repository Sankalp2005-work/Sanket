import asyncio
import logging
import threading
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.admin import router as admin_router
from app.api.analytics import router as analytics_router
from app.api.auth import router as auth_router
from app.api.channels import router as channels_router
from app.api.linked_phone import router as linked_phone_router
from app.api.dedup import router as dedup_router
from app.api.eval import router as eval_router
from app.api.grievances import router as grievances_router
from app.api.health import router as health_router
from app.api.india import router as india_router
from app.api.intake import router as intake_router
from app.api.ops import router as ops_router
from app.api.public import router as public_router
from app.api.resolution import router as resolution_router
from app.api.sahayak import router as sahayak_router
from app.api.triage import router as triage_router
from app.api.triage import warm_up as warm_up_sentinel
from app.api.voice import router as voice_router
from app.api.resolution_call import router as resolution_call_router
from app.api.demo_data import router as demo_data_router
from app.core.access import officer_gate
from app.core.config import get_settings
from app.core.deploy_check import HOSTED_ENVS, app_env, enforce_or_raise
from app.core.rate_limit import rate_limit
from app.services import intake_callback

settings = get_settings()

# One readable line per event on stdout (collected by `docker compose logs`). Without this,
# the app's INFO logs (loop sweeps, provider fallbacks) would be dropped.
logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
# Provider calls (LLM, WhatsApp, SMS) are not logged one by one.
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)


def _warm_sentinel() -> None:
    try:
        warm_up_sentinel()
    except Exception:  # noqa: BLE001 — warm-up is best effort; first request trains instead
        logging.getLogger(__name__).warning("Sentinel warm-up skipped", exc_info=True)


@asynccontextmanager
async def lifespan(_: FastAPI):
    # APP_ENV=production/demo: refuse to start with unsafe settings or missing keys.
    report = enforce_or_raise(settings)
    for warning in report.warnings if app_env(settings) in HOSTED_ENVS else []:
        logging.getLogger(__name__).warning("Deployment: %s", warning)
    if settings.sentinel_enabled:
        # Train the offline model in the background so the first complaint is not slowed down.
        threading.Thread(target=_warm_sentinel, name="sentinel-warmup", daemon=True).start()
    from app.services.loop_watchdog import start_background_sweeps

    start_background_sweeps()
    callback_worker = asyncio.create_task(intake_callback.run()) if intake_callback.ready() else None
    try:
        yield
    finally:
        if callback_worker:
            callback_worker.cancel()
            with suppress(asyncio.CancelledError):
                await callback_worker


# A hosted server (production or public demo): API docs off, CORS only for the web app.
_production = app_env(settings) in HOSTED_ENVS
app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Structured AI for Natural-language Knowledge Extraction & Triage",
    lifespan=lifespan,
    # The interactive API docs list every officer route; keep them off a public server.
    docs_url=None if _production else "/docs",
    redoc_url=None if _production else "/redoc",
    openapi_url=None if _production else "/openapi.json",
)

cors_origins = (
    [settings.frontend_origin]
    if _production
    else list({settings.frontend_origin, "http://localhost:3000", "http://127.0.0.1:3000"})
)

# Officer routes need OFFICER_ACCESS_KEY once it is set. Added before CORS so that CORS
# (the outer middleware) also decorates the 401 answers.
app.middleware("http")(officer_gate)
# Outside the officer gate (so floods are refused before any work), inside CORS.
app.middleware("http")(rate_limit)

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

app.include_router(health_router)
app.include_router(auth_router)
app.include_router(public_router)
app.include_router(intake_router)
app.include_router(grievances_router)
app.include_router(dedup_router)
app.include_router(analytics_router)
app.include_router(admin_router)
app.include_router(eval_router)
app.include_router(triage_router)
app.include_router(resolution_router)
app.include_router(sahayak_router)
app.include_router(channels_router)
app.include_router(voice_router)
app.include_router(resolution_call_router)
app.include_router(demo_data_router)
app.include_router(linked_phone_router)
app.include_router(ops_router)
app.include_router(india_router)
