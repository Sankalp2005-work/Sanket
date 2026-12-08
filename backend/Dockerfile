# SANKET API. Build from the repository root (the API reads ../config and ../eval):
#   docker build -f backend/Dockerfile -t sanket-api .
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /srv/backend

COPY backend/requirements.txt ./requirements.txt
RUN pip install -r requirements.txt

# Same layout as the repository: /srv/backend, /srv/config, /srv/eval.
COPY backend/ /srv/backend/
COPY config/ /srv/config/
COPY eval/ /srv/eval/

RUN useradd --create-home --uid 10001 sanket \
    && mkdir -p /srv/.sanket \
    && chown -R sanket:sanket /srv/.sanket /srv/config \
    && chmod +x /srv/backend/docker-entrypoint.sh
USER sanket

EXPOSE 8001
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:' + __import__('os').environ.get('PORT', '8001') + '/health/live', timeout=8)"

ENTRYPOINT ["/srv/backend/docker-entrypoint.sh"]
