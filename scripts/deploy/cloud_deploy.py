"""Deploy the public demo: Neon (database) → Render (API image from GHCR) → Vercel (web).

No GitHub app is needed on the repository: GitHub Actions pushes the API image to GHCR
(.github/workflows/api-image.yml), Render runs that image, and the web app is uploaded to
Vercel from this machine. See docs/DEPLOY_CLOUD.md, option B.

Secrets live in a folder outside the repository (default ~/.sanket-deploy, or
SANKET_DEPLOY_DIR), one value per file, and are never printed:

    neon_database_url.txt   Neon connection string (direct, not pooled)
    render_api_key.txt      Render → Account settings → API keys
    vercel_token.txt        vercel.com/account/tokens
    ghcr_username.txt       your GitHub username
    ghcr_token.txt          GitHub classic token with only "read:packages"
    groq_api_key.txt        optional: a fresh Groq key for the LLM
    officer_access_key.txt  created here if missing (give it to people demoing the officer side)
    contact_encryption_key.txt  created here if missing (back it up: it decrypts stored numbers)

Usage (from the repository root):
    backend/.venv/Scripts/python scripts/deploy/cloud_deploy.py check
    backend/.venv/Scripts/python scripts/deploy/cloud_deploy.py all
Steps can be run one by one: check, db, render, vercel, wire, verify.
"""

from __future__ import annotations

import base64
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import httpx

ROOT = Path(__file__).resolve().parents[2]
SECRETS = Path(os.environ.get("SANKET_DEPLOY_DIR", Path.home() / ".sanket-deploy"))
STATE = SECRETS / "state.json"
RENDER = "https://api.render.com/v1"
SERVICE_NAME = "sanket-api"
VERCEL_PROJECT = "sanket"
IMAGE = "ghcr.io/sankalp2005-work/sanket-api:latest"
VERCEL_JSON = ROOT / "frontend" / "vercel.json"


# ----------------------------------------------------------------------------- helpers
def say(msg: str) -> None:
    print(f"[deploy] {msg}", flush=True)


def secret(name: str, required: bool = True) -> str:
    path = SECRETS / f"{name}.txt"
    value = path.read_text(encoding="utf-8").strip() if path.exists() else ""
    if required and not value:
        sys.exit(f"[deploy] Missing {path}. See the docstring of this script.")
    return value


def generated(name: str, make) -> str:
    path = SECRETS / f"{name}.txt"
    if not path.exists() or not path.read_text(encoding="utf-8").strip():
        path.write_text(make(), encoding="utf-8")
        say(f"Created {path.name} (kept only in {SECRETS}).")
    return path.read_text(encoding="utf-8").strip()


def state() -> dict:
    return json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}


def save_state(**values: str) -> None:
    data = {**state(), **values}
    STATE.write_text(json.dumps(data, indent=2), encoding="utf-8")


def database_url() -> str:
    url = secret("neon_database_url")
    url = re.sub(r"^postgres(ql)?(\+\w+)?://", "postgresql+psycopg://", url)
    parsed = urlsplit(url)
    if parsed.scheme != "postgresql+psycopg" or not parsed.hostname:
        sys.exit("[deploy] neon_database_url.txt must contain the PostgreSQL connection URL.")
    if parsed.hostname.split(".")[0].endswith("-pooler"):
        sys.exit("[deploy] Use Neon's direct connection URL with connection pooling turned off.")
    if "sslmode" not in parse_qs(parsed.query):
        url += ("&" if "?" in url else "?") + "sslmode=require"
    return url


def render_client() -> httpx.Client:
    return httpx.Client(base_url=RENDER, timeout=30.0,
                        headers={"Authorization": f"Bearer {secret('render_api_key')}", "Accept": "application/json"})


def check_response(resp: httpx.Response, what: str) -> object:
    if resp.status_code >= 400:
        sys.exit(f"[deploy] {what} failed: HTTP {resp.status_code}. Check the Render dashboard and API key permissions.")
    return resp.json() if resp.content else None


# ----------------------------------------------------------------------------- check
def step_check() -> None:
    SECRETS.mkdir(parents=True, exist_ok=True)
    missing = [n for n in ("neon_database_url", "render_api_key", "vercel_token", "ghcr_username", "ghcr_token")
               if not secret(n, required=False)]
    if missing:
        sys.exit(f"[deploy] Put these files in {SECRETS}: " + ", ".join(f"{n}.txt" for n in missing))
    say("All required secret files are present.")
    failures = []
    if not secret("groq_api_key", required=False):
        say("No groq_api_key.txt: complaints will be routed by the offline Sentinel model only.")
    user, token = secret("ghcr_username"), secret("ghcr_token")
    basic = base64.b64encode(f"{user}:{token}".encode()).decode()
    r = httpx.get("https://ghcr.io/token", params={"scope": "repository:sankalp2005-work/sanket-api:pull"},
                  headers={"Authorization": f"Basic {basic}"}, timeout=20)
    if r.status_code != 200:
        failures.append("GHCR")
        say(f"GHCR login failed (HTTP {r.status_code}): the token needs read:packages and access to the package.")
    else:
        manifest = httpx.get("https://ghcr.io/v2/sankalp2005-work/sanket-api/manifests/latest", timeout=20,
                             headers={"Authorization": f"Bearer {r.json().get('token', '')}",
                                      "Accept": "application/vnd.oci.image.index.v1+json, "
                                                "application/vnd.docker.distribution.manifest.v2+json"})
        say("GHCR: the image is readable with this token." if manifest.status_code == 200
            else f"GHCR: cannot read the image (HTTP {manifest.status_code}).")
        if manifest.status_code != 200:
            failures.append("GHCR")
    with render_client() as c:
        _owner_id(c)
    say("Render workspace is accessible.")
    r = httpx.get("https://api.vercel.com/v2/user", headers={"Authorization": f"Bearer {secret('vercel_token')}"},
                  timeout=20)
    say("Vercel token works." if r.status_code == 200 else f"Vercel token rejected (HTTP {r.status_code}).")
    if r.status_code != 200:
        failures.append("Vercel")
    code = _python(["-c", "from sqlalchemy import create_engine, text; import os; "
                          "e=create_engine(os.environ['DATABASE_URL'], connect_args={'connect_timeout': 20}); "
                          "c=e.connect(); print(c.execute(text('select version()')).scalar()[:40])"])
    say("Neon reachable from this machine." if code == 0 else "Neon not reachable from this machine (see above).")
    if code != 0:
        failures.append("Neon")
    if failures:
        sys.exit("[deploy] Preflight failed for " + ", ".join(failures))


def _python(args: list[str]) -> int:
    env = {**os.environ, "DATABASE_URL": database_url()}
    pg_bin = ROOT / "backend" / ".venv" / "Lib" / "site-packages" / "pgserver" / "pginstall" / "bin"
    if pg_bin.exists():
        env["PATH"] = str(pg_bin) + os.pathsep + env.get("PATH", "")
    return subprocess.call([sys.executable, *args], cwd=ROOT / "backend", env=env)


# ----------------------------------------------------------------------------- db
def step_db() -> None:
    say("Applying migrations on Neon...")
    if _python(["-m", "alembic", "upgrade", "head"]) != 0:
        sys.exit("[deploy] Migrations failed. Check the direct Neon URL and the database role's permissions.")
    say("Initializing demo data if the database has no complaints...")
    if _python(["-m", "scripts.seed_demo", "--if-empty"]) != 0:
        sys.exit("[deploy] Seeding failed.")
    say("Database ready.")


# ----------------------------------------------------------------------------- render
def env_vars(frontend_url: str, api_url: str) -> list[dict]:
    fernet = generated("contact_encryption_key", lambda: base64.urlsafe_b64encode(os.urandom(32)).decode())
    officer = generated("officer_access_key", lambda: secrets.token_urlsafe(32))
    values = {
        "APP_ENV": "demo", "DEMO_OUTBOX": "true", "CITIZEN_OTP_REQUIRED": "true", "RATE_LIMIT_ENABLED": "true",
        "DATABASE_URL": database_url(), "DB_POOL_SIZE": "5", "DB_MAX_OVERFLOW": "5", "DB_CONNECT_TIMEOUT": "15",
        "CONTACT_ENCRYPTION_KEY": fernet, "OFFICER_ACCESS_KEY": officer,
        "FRONTEND_ORIGIN": frontend_url, "PUBLIC_WEB_URL": frontend_url, "PUBLIC_BASE_URL": api_url,
        "LLM_BASE_URL": "https://api.groq.com/openai/v1", "LLM_MODEL": "openai/gpt-oss-120b",
        "LLM_REASONING_EFFORT": "low", "LLM_FALLBACK_MODEL": "openai/gpt-oss-20b",
        "ASR_API_URL": "https://api.groq.com/openai/v1/audio/transcriptions", "ASR_MODEL": "whisper-large-v3",
        "VISION_API_URL": "https://api.groq.com/openai/v1/chat/completions", "VISION_MODEL": "qwen/qwen3.8-27b",
        "TWILIO_VALIDATE_SIGNATURE": "true", "INTAKE_CALLBACK_ENABLED": "false",
        "LOOP_SWEEP_INTERVAL_MINUTES": "180", "SMS_PROVIDER": "off", "HELPLINE_NUMBER": "1076",
        "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
    }
    return [{"key": k, "value": v} for k, v in (values | optional_env_vars()).items()]


def optional_env_vars() -> dict[str, str]:
    values = {}
    groq = secret("groq_api_key", required=False)
    if groq:
        values["LLM_API_KEY"] = groq
    # Optional channel settings: any file named env_<KEY>.txt becomes that variable
    # (e.g. env_HTTPSMS_API_KEY.txt, env_TWILIO_AUTH_TOKEN.txt, env_SMS_PROVIDER.txt).
    for path in sorted(SECRETS.glob("env_*.txt")):
        value = path.read_text(encoding="utf-8").strip()
        if value:
            values[path.stem[4:]] = value
    return values


def _owner_id(c: httpx.Client) -> str:
    owners = check_response(c.get("/owners", params={"limit": 20}), "List Render workspaces")
    if not owners:
        sys.exit("[deploy] No Render workspace found for this API key.")
    owner_id = secret("render_owner_id", required=False)
    if owner_id:
        if any(row["owner"]["id"] == owner_id for row in owners):
            return owner_id
        sys.exit("[deploy] render_owner_id.txt does not match a workspace accessible to the Render API key.")
    if len(owners) != 1:
        sys.exit("[deploy] Multiple Render workspaces are available. Put the target ID in render_owner_id.txt.")
    return owners[0]["owner"]["id"]


def _find_service(c: httpx.Client, owner: str) -> dict | None:
    rows = check_response(c.get("/services", params={"name": SERVICE_NAME, "ownerId": owner, "limit": 20}),
                          "List Render services")
    for row in rows or []:
        if row["service"]["name"] == SERVICE_NAME:
            return row["service"]
    return None


def _wait_live(c: httpx.Client, service_id: str, deploy_id: str, minutes: int = 20) -> None:
    deadline = time.monotonic() + minutes * 60
    last = ""
    while time.monotonic() < deadline:
        deploy = check_response(c.get(f"/services/{service_id}/deploys/{deploy_id}"), "Deploy status")
        status = deploy["status"]
        if status != last:
            say(f"Render deploy: {status}")
            last = status
        if status == "live":
            return
        if status.endswith("failed") or status in {"canceled", "deactivated"}:
            sys.exit("[deploy] Render deploy failed: open the service's Logs in the Render dashboard.")
        time.sleep(15)
    sys.exit("[deploy] Render deploy did not go live in time.")


def _update_render_env(c: httpx.Client, service_id: str, values: dict[str, str]) -> None:
    for key, value in values.items():
        check_response(c.put(f"/services/{service_id}/env-vars/{key}", json={"value": value}),
                       f"Set Render variable {key}")


def _deploy_render(c: httpx.Client, service_id: str) -> None:
    deploy = check_response(c.post(f"/services/{service_id}/deploys", json={"imageUrl": IMAGE}), "Start Render deploy")
    _wait_live(c, service_id, deploy["id"])


def step_render() -> None:
    st = state()
    with render_client() as c:
        owner = _owner_id(c)
        service = _find_service(c, owner)
        frontend_url = st.get("frontend_url", "https://sanket.vercel.app")
        if service is None:
            username = secret("ghcr_username")
            creds = check_response(c.get("/registrycredentials", params={
                "name": "ghcr-sanket", "type": "GITHUB", "username": username, "ownerId": owner,
            }), "List Render registry credentials")
            cred = creds[0] if creds else check_response(c.post("/registrycredentials", json={
                "name": "ghcr-sanket", "registry": "GITHUB", "username": username,
                "authToken": secret("ghcr_token"), "ownerId": owner,
            }), "Create GHCR credential")
            api_guess = f"https://{SERVICE_NAME}.onrender.com"
            created = check_response(c.post("/services", json={
                "type": "web_service", "name": SERVICE_NAME, "ownerId": owner,
                "image": {"ownerId": owner, "imagePath": IMAGE, "registryCredentialId": cred["id"]},
                "autoDeployTrigger": "off",
                "envVars": env_vars(frontend_url, api_guess),
                "serviceDetails": {"runtime": "image", "plan": "free", "region": "singapore",
                                   "healthCheckPath": "/health/live", "numInstances": 1},
            }), "Create Render service")
            service = created["service"]
            say(f"Created Render service {service['id']}.")
        elif (service.get("imagePath") or "").split(":")[0] != IMAGE.split(":")[0]:
            sys.exit("[deploy] The Render service name is already used by another deployment. Use its existing setup.")
        api_url = (service.get("serviceDetails") or {}).get("url") or f"https://{SERVICE_NAME}.onrender.com"
        save_state(service_id=service["id"], api_url=api_url, dashboard=service.get("dashboardUrl", ""))
        values = optional_env_vars() | {"DATABASE_URL": database_url(), "PUBLIC_BASE_URL": api_url}
        _update_render_env(c, service["id"], values)
        say(f"Deploying {IMAGE} to {api_url} (first start takes a few minutes)...")
        _deploy_render(c, service["id"])
    say(f"API live: {api_url}")


# ----------------------------------------------------------------------------- vercel
def _point_rewrite_at(api_url: str) -> None:
    config = json.loads(VERCEL_JSON.read_text(encoding="utf-8"))
    for rule in config.get("rewrites", []):
        if rule.get("source") == "/api/:path*":
            wanted = api_url.rstrip("/") + "/:path*"
            if rule["destination"] != wanted:
                rule["destination"] = wanted
                VERCEL_JSON.write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
                say(f"frontend/vercel.json now proxies /api to {api_url} (commit this change).")


def _vercel(args: list[str]) -> str:
    npx = shutil.which("npx.cmd" if os.name == "nt" else "npx")
    if npx is None:
        sys.exit("[deploy] Install Node.js and npm to run the Vercel CLI.")
    cmd = [npx, "-y", "vercel@latest", *args, "--token", secret("vercel_token")]
    shown = " ".join(a for a in cmd[:-2]) + " --token ***"
    say(f"$ {shown}")
    proc = subprocess.run(cmd, cwd=ROOT / "frontend", capture_output=True, text=True, encoding="utf-8",
                          errors="replace", env={**os.environ, "VERCEL_TELEMETRY_DISABLED": "1"})
    out = (proc.stdout or "") + (proc.stderr or "")
    print(out.replace(secret("vercel_token"), "***")[-1500:])
    if proc.returncode != 0:
        sys.exit("[deploy] Vercel command failed.")
    return out


def step_vercel() -> None:
    api_url = state().get("api_url")
    if not api_url:
        sys.exit("[deploy] Run the render step first (the web app proxies /api to the API).")
    _point_rewrite_at(api_url)
    _vercel(["link", "--yes", "--project", VERCEL_PROJECT])
    out = _vercel(["deploy", "--prod", "--yes"])
    headers = {"Authorization": f"Bearer {secret('vercel_token')}"}
    project = httpx.get(f"https://api.vercel.com/v9/projects/{VERCEL_PROJECT}", headers=headers, timeout=20)
    aliases = []
    if project.status_code == 200:
        aliases = ((project.json().get("targets") or {}).get("production") or {}).get("alias") or []
    stable = sorted((a for a in aliases if a.endswith(".vercel.app")), key=len)
    if stable:
        frontend_url = "https://" + stable[0]
    else:
        urls = re.findall(r"https://[a-z0-9.-]+\.vercel\.app", out)
        if not urls:
            sys.exit("[deploy] Could not find the Vercel URL in the output.")
        frontend_url = urls[-1]
    save_state(frontend_url=frontend_url)
    say(f"Web app live: {frontend_url}")


# ----------------------------------------------------------------------------- wire + verify
def step_wire() -> None:
    st = state()
    if not st.get("service_id") or not st.get("frontend_url"):
        sys.exit("[deploy] Run render and vercel first.")
    with render_client() as c:
        _update_render_env(c, st["service_id"], {
            "FRONTEND_ORIGIN": st["frontend_url"], "PUBLIC_WEB_URL": st["frontend_url"],
        })
        say("Render now knows the web address; redeploying...")
        _deploy_render(c, st["service_id"])


def _healthy_demo(response: httpx.Response) -> bool:
    payload = response.json()
    return (payload.get("app_env") == "demo" and payload.get("status") == "healthy"
            and payload.get("components", {}).get("database", {}).get("status") == "healthy")


def step_verify() -> None:
    st = state()
    if not st.get("api_url") or not st.get("frontend_url"):
        sys.exit("[deploy] Run render and vercel first.")
    api_url, frontend_url = st["api_url"], st["frontend_url"]
    checks = [
        ("API liveness", f"{api_url}/health/live", 200, lambda r: r.json().get("status") == "alive"),
        ("API + database", f"{api_url}/health", 200, _healthy_demo),
        ("Web app", frontend_url, 200, lambda r: '<div id="root"' in r.text),
        ("SPA deep link", f"{frontend_url}/track", 200, lambda r: '<div id="root"' in r.text),
        ("App manifest", f"{frontend_url}/manifest.webmanifest", 200, lambda r: bool(r.json().get("start_url"))),
        ("Vercel API proxy", f"{frontend_url}/api/health", 200, _healthy_demo),
        ("Officer access gate", f"{frontend_url}/api/grievances", 401,
         lambda r: r.json().get("code") == "officer_key_required"),
    ]
    ok = True
    for name, url, status, validate in checks:
        try:
            r = httpx.get(url, timeout=90, follow_redirects=True)
            good = r.status_code == status and validate(r)
            say(f"{'PASS' if good else 'FAIL'} {name}: HTTP {r.status_code} {url}")
            ok = ok and good
        except (httpx.HTTPError, ValueError, AttributeError) as exc:
            say(f"FAIL {name}: {type(exc).__name__} {url}")
            ok = False
    if not ok:
        sys.exit("[deploy] One or more deployment checks failed.")
    say(f"Site: {frontend_url}  API: {api_url}  Officer key: {SECRETS / 'officer_access_key.txt'}")


STEPS = {"check": step_check, "db": step_db, "render": step_render, "vercel": step_vercel,
         "wire": step_wire, "verify": step_verify}

if __name__ == "__main__":
    sys.stdout.reconfigure(errors="backslashreplace")
    wanted = sys.argv[1:] or ["check"]
    if wanted == ["all"]:
        wanted = ["check", "db", "render", "vercel", "wire", "verify"]
    SECRETS.mkdir(parents=True, exist_ok=True)
    for name in wanted:
        if name not in STEPS:
            sys.exit(f"Unknown step {name}; choose from {', '.join(STEPS)} or all")
        try:
            STEPS[name]()
        except httpx.HTTPError as exc:
            sys.exit(f"[deploy] {name} failed: {type(exc).__name__}. Check network access and retry the step.")
