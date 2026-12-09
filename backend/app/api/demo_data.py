"""Load the synthetic demo dataset from the admin page (demo servers only).

A fresh cloud deployment starts with an empty database, so the map, briefing and evaluation
pages look bare. Instead of a shell on the host, a signed-in officer can load the 1,500
synthetic complaints (and the evaluation run) here. Guard rails:

- only when APP_ENV is demo/development and DEMO_OUTBOX is on (never in production);
- only while the database holds fewer than ``MAX_EXISTING`` complaints, so once the demo data
  is in, nobody can wipe it again from the browser;
- one load at a time, in the background (it takes about a minute).
"""

from __future__ import annotations

import logging
import threading
import time
from typing import Optional

from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel
from sqlalchemy import func, select

from app.core.access import officer_actor
from app.core.config import get_settings
from app.core.db import get_session_factory
from app.models import Grievance

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/admin/demo-data", tags=["admin"])

MAX_EXISTING = 200
_lock = threading.Lock()
_state: dict = {"state": "idle", "started_at": None, "finished_at": None, "summary": None, "error": None, "by": None}


class DemoDataStatus(BaseModel):
    available: bool
    reason: Optional[str] = None
    complaints: int
    can_load: bool
    state: str
    started_at: Optional[float] = None
    finished_at: Optional[float] = None
    summary: Optional[dict] = None
    error: Optional[str] = None


def _demo_server() -> bool:
    s = get_settings()
    return s.app_env.strip().lower() in {"demo", "development"} and s.demo_outbox


def _count() -> int:
    with get_session_factory()() as db:
        return int(db.execute(select(func.count()).select_from(Grievance)).scalar_one())


def _status() -> DemoDataStatus:
    n = _count()
    available = _demo_server()
    with _lock:
        st = dict(_state)
    reason = None
    if not available:
        reason = "Only on demo servers (APP_ENV=demo and DEMO_OUTBOX=true)."
    elif n >= MAX_EXISTING:
        reason = f"The database already holds {n} complaints; demo data loads only into a near-empty database."
    return DemoDataStatus(
        available=available, reason=reason, complaints=n,
        can_load=available and n < MAX_EXISTING and st["state"] != "running",
        state=st["state"], started_at=st["started_at"], finished_at=st["finished_at"],
        summary=st["summary"], error=st["error"],
    )


@router.get("", response_model=DemoDataStatus)
def demo_data_status() -> DemoDataStatus:
    return _status()


def _run(actor: str) -> None:
    try:
        from scripts.seed_demo import reset_and_seed_demo

        with get_session_factory()() as db:
            summary = reset_and_seed_demo(db)
        from app.api.public import reset_cache

        reset_cache()
        with _lock:
            _state.update(state="done", finished_at=time.time(), summary=summary)
        logger.info("Demo data loaded by %s: %s", actor, summary)
    except Exception as exc:  # noqa: BLE001 - reported on the admin page
        logger.exception("Demo data load failed")
        with _lock:
            _state.update(state="failed", finished_at=time.time(), error=f"{type(exc).__name__}: {str(exc)[:200]}")


@router.post("/load", response_model=DemoDataStatus, status_code=status.HTTP_202_ACCEPTED)
def load_demo_data(request: Request) -> DemoDataStatus:
    if not _demo_server():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Only on demo servers.")
    if _count() >= MAX_EXISTING:
        raise HTTPException(status.HTTP_409_CONFLICT, "Demo data loads only into a near-empty database.")
    actor = officer_actor(request, None)
    with _lock:
        if _state["state"] == "running":
            raise HTTPException(status.HTTP_409_CONFLICT, "Demo data is already loading.")
        _state.update(state="running", started_at=time.time(), finished_at=None, summary=None, error=None, by=actor)
    if get_settings().messaging_sync:
        _run(actor)  # tests: inline
    else:
        threading.Thread(target=_run, args=(actor,), name="demo-data", daemon=True).start()
    return _status()


def reset_state() -> None:
    with _lock:
        _state.update(state="idle", started_at=None, finished_at=None, summary=None, error=None, by=None)
