#!/bin/sh
# Start the SANKET API in a container: migrate, optionally seed demo data, then serve.
set -eu

# Any other command (e.g. "python -m app.core.deploy_check") runs instead of the server.
if [ "$#" -gt 0 ]; then
  exec "$@"
fi

echo "[sanket] Applying database migrations..."
python -m alembic upgrade head

# SEED_DEMO=true loads the 1,500-complaint demo dataset when the database is empty.
# Never set it for a real deployment.
if [ "${SEED_DEMO:-false}" = "true" ]; then
  count=$(python -c "
from sqlalchemy import func, select
from app.core.db import get_session_factory
from app.models import Grievance
with get_session_factory()() as s:
    print(s.execute(select(func.count()).select_from(Grievance)).scalar_one())
")
  if [ "$count" = "0" ]; then
    echo "[sanket] Empty database: loading the demo dataset (SEED_DEMO=true)..."
    python -m scripts.seed_demo
  fi
fi

# One worker: the loop watchdog and the offline Sentinel model live in this process.
# --proxy-headers: the web container's nginx forwards the client's address and scheme.
exec python -m uvicorn app.main:app \
  --host 0.0.0.0 --port "${PORT:-8001}" \
  --proxy-headers --forwarded-allow-ips="*" \
  --workers 1
