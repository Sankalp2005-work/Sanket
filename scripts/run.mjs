import { spawn, spawnSync } from "node:child_process";
import fs from "node:fs";
import http from "node:http";
import net from "node:net";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { parseEnv } from "node:util";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const ROOT_DIR = path.resolve(__dirname, "..");
const BACKEND_DIR = path.join(ROOT_DIR, "backend");
const FRONTEND_DIR = path.join(ROOT_DIR, "frontend");
const STATE_DIR = path.join(ROOT_DIR, ".sanket");
const PGDATA_DIR = path.join(STATE_DIR, "pgdata");
const PGLOG_FILE = path.join(STATE_DIR, "postgres.log");

const IS_WIN = process.platform === "win32";
const VENV_DIR = path.join(BACKEND_DIR, ".venv");
const VENV_BIN = path.join(VENV_DIR, IS_WIN ? "Scripts" : "bin");
const VENV_PYTHON = path.join(VENV_BIN, IS_WIN ? "python.exe" : "python");

const args = new Set(process.argv.slice(2));
const FORCE_SEED = args.has("--seed") || args.has("--seed-only");
const SEED_ONLY = args.has("--seed-only");
const RUN_TESTS = args.has("--test");
const OPEN_BROWSER = args.has("--open");

const PG_HOST = "127.0.0.1";
const PG_PORT = 5433;
const API_PORT = Number(process.env.SANKET_API_PORT) || 8001;
// Frontend port: 3000 by default; set SANKET_WEB_PORT when 3000 is taken by another app.
const WEB_PORT = Number(process.env.SANKET_WEB_PORT) || 3000;

let startedLocalPg = false;
let localPgBinDir = null;
const activeChildren = [];
let shuttingDown = false;

function logStep(msg) {
  console.log(`\x1b[36m[sanket]\x1b[0m ${msg}`);
}

function logWarn(msg) {
  console.warn(`\x1b[33m[sanket]\x1b[0m ${msg}`);
}

function logErr(msg) {
  console.error(`\x1b[31m[sanket]\x1b[0m ${msg}`);
}

function isPortOpen(host, port, timeoutMs = 800) {
  return new Promise((resolve) => {
    const socket = new net.Socket();
    let settled = false;
    const done = (result) => {
      if (!settled) {
        settled = true;
        socket.destroy();
        resolve(result);
      }
    };
    socket.setTimeout(timeoutMs);
    socket.once("connect", () => done(true));
    socket.once("timeout", () => done(false));
    socket.once("error", () => done(false));
    socket.connect(port, host);
  });
}

async function waitForPort(host, port, timeoutMs = 30000) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    if (await isPortOpen(host, port, 600)) {
      return true;
    }
    await new Promise((r) => setTimeout(r, 400));
  }
  return false;
}

function checkHttpReady(url) {
  return new Promise((resolve) => {
    const req = http.get(url, { timeout: 5000 }, (res) => {
      res.resume();
      resolve(res.statusCode >= 200 && res.statusCode < 500);
    });
    req.on("timeout", () => {
      req.destroy();
      resolve(false);
    });
    req.on("error", () => resolve(false));
  });
}

async function waitForHttp(url, timeoutMs = 90000) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline && !shuttingDown) {
    if (await checkHttpReady(url)) {
      return true;
    }
    await new Promise((r) => setTimeout(r, 800));
  }
  return false;
}

function runChecked(cmd, cmdArgs, options = {}) {
  const res = spawnSync(cmd, cmdArgs, {
    stdio: "inherit",
    ...options,
  });
  if (res.error) {
    throw res.error;
  }
  if (res.status !== 0) {
    throw new Error(`Command failed (${res.status}): ${cmd} ${cmdArgs.join(" ")}`);
  }
  return res;
}

function runNpmSync(npmArgs, cwd) {
  if (IS_WIN) {
    return runChecked("cmd.exe", ["/d", "/s", "/c", "npm", ...npmArgs], { cwd });
  }
  return runChecked("npm", npmArgs, { cwd });
}

function spawnPrefixed(label, colorCode, cmd, cmdArgs, cwd) {
  const child = spawn(cmd, cmdArgs, {
    cwd,
    env: process.env,
    stdio: ["ignore", "pipe", "pipe"],
  });
  activeChildren.push(child);

  const forwardLines = (stream, isErr = false) => {
    let buffer = "";
    stream.on("data", (chunk) => {
      buffer += chunk.toString();
      const lines = buffer.split(/\r?\n/);
      buffer = lines.pop() ?? "";
      for (const line of lines) {
        if (line.length > 0) {
          const target = isErr ? process.stderr : process.stdout;
          target.write(`\x1b[${colorCode}m[${label}]\x1b[0m ${line}\n`);
        }
      }
    });
    stream.on("end", () => {
      if (buffer.length > 0) {
        const target = isErr ? process.stderr : process.stdout;
        target.write(`\x1b[${colorCode}m[${label}]\x1b[0m ${buffer}\n`);
      }
    });
  };

  forwardLines(child.stdout, false);
  forwardLines(child.stderr, true);
  return child;
}

function ensureEnvFiles() {
  const backendEnv = path.join(BACKEND_DIR, ".env");
  const backendExample = path.join(BACKEND_DIR, ".env.example");
  if (!fs.existsSync(backendEnv) && fs.existsSync(backendExample)) {
    fs.copyFileSync(backendExample, backendEnv);
    logStep("Created backend/.env from backend/.env.example");
  }

  const frontendEnv = path.join(FRONTEND_DIR, ".env.local");
  const frontendExample = path.join(FRONTEND_DIR, ".env.example");
  if (!fs.existsSync(frontendEnv) && fs.existsSync(frontendExample)) {
    fs.copyFileSync(frontendExample, frontendEnv);
    logStep("Created frontend/.env.local from frontend/.env.example");
  }
}

function loadProjectDatabase() {
  if (process.env.DATABASE_URL || FORCE_SEED || RUN_TESTS) {
    return;
  }
  // Neon CLI writes to .env.local, or updates .env when it exists.
  for (const filename of [".env.local", ".env"]) {
    const envPath = path.join(ROOT_DIR, filename);
    if (!fs.existsSync(envPath)) continue;
    const { DATABASE_URL, DATABASE_URL_UNPOOLED } = parseEnv(fs.readFileSync(envPath, "utf8"));
    if (!DATABASE_URL) continue;
    process.env.DATABASE_URL = DATABASE_URL;
    if (DATABASE_URL_UNPOOLED) process.env.DATABASE_URL_UNPOOLED ??= DATABASE_URL_UNPOOLED;
    return;
  }
}

function findSystemPython() {
  const candidates = IS_WIN
    ? [
        ["py", ["-3"]],
        ["python", []],
        ["python3", []],
      ]
    : [
        ["python3", []],
        ["python", []],
      ];
  for (const [bin, baseArgs] of candidates) {
    const check = spawnSync(bin, [...baseArgs, "--version"], { stdio: "ignore" });
    if (check.status === 0) {
      return { bin, baseArgs };
    }
  }
  throw new Error("Python 3.11+ not found in PATH. Install Python and retry.");
}

function ensureDependencies() {
  if (!fs.existsSync(VENV_PYTHON)) {
    logStep("Creating backend Python virtual environment...");
    const py = findSystemPython();
    runChecked(py.bin, [...py.baseArgs, "-m", "venv", VENV_DIR], { cwd: BACKEND_DIR });
    logStep("Installing backend requirements...");
    runChecked(VENV_PYTHON, ["-m", "pip", "install", "-r", "requirements.txt"], {
      cwd: BACKEND_DIR,
    });
  }

  const viteBin = path.join(
    FRONTEND_DIR,
    "node_modules",
    ".bin",
    IS_WIN ? "vite.cmd" : "vite"
  );
  if (!fs.existsSync(viteBin)) {
    logStep("Installing frontend Node dependencies...");
    runNpmSync(["install"], FRONTEND_DIR);
  }
}

function findLocalPostgresBinDir() {
  if (IS_WIN) {
    const base = "C:\\Program Files\\PostgreSQL";
    if (fs.existsSync(base)) {
      const versions = fs
        .readdirSync(base)
        .filter((name) => /^\d+$/.test(name))
        .sort((a, b) => Number(b) - Number(a));
      for (const ver of versions) {
        const candidate = path.join(base, ver, "bin");
        if (fs.existsSync(path.join(candidate, "pg_ctl.exe"))) {
          return candidate;
        }
      }
    }
  }
  const probe = spawnSync(IS_WIN ? "where.exe" : "which", ["pg_ctl"], {
    encoding: "utf-8",
  });
  if (probe.status === 0 && probe.stdout.trim()) {
    return path.dirname(probe.stdout.trim().split(/\r?\n/)[0]);
  }
  return null;
}

function tryDockerComposeUp() {
  const dockerCheck = spawnSync("docker", ["info"], { stdio: "ignore" });
  if (dockerCheck.status !== 0) {
    return false;
  }
  logStep("Starting PostgreSQL + pgvector and Redis via Docker Compose...");
  const up = spawnSync("docker", ["compose", "up", "-d"], {
    cwd: ROOT_DIR,
    stdio: "inherit",
  });
  return up.status === 0;
}

function provisionLocalPostgresRoles(binDir) {
  const psqlExe = path.join(binDir, IS_WIN ? "psql.exe" : "psql");
  const sql = `
DO $$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'sanket') THEN
    CREATE ROLE sanket WITH LOGIN PASSWORD 'sanket_dev_password' SUPERUSER CREATEDB;
  ELSE
    ALTER ROLE sanket WITH LOGIN PASSWORD 'sanket_dev_password' SUPERUSER CREATEDB;
  END IF;
END
$$;
`;
  spawnSync(psqlExe, ["-h", PG_HOST, "-p", String(PG_PORT), "-U", "postgres", "-d", "postgres", "-c", sql], {
    stdio: "inherit",
  });

  const dbCheck = spawnSync(
    psqlExe,
    ["-h", PG_HOST, "-p", String(PG_PORT), "-U", "postgres", "-d", "postgres", "-tAc", "SELECT 1 FROM pg_database WHERE datname='sanket_db'"],
    { encoding: "utf-8" }
  );
  if ((dbCheck.stdout || "").trim() !== "1") {
    runChecked(
      psqlExe,
      ["-h", PG_HOST, "-p", String(PG_PORT), "-U", "postgres", "-d", "postgres", "-c", "CREATE DATABASE sanket_db OWNER sanket;"],
      { cwd: ROOT_DIR }
    );
  }
  runChecked(
    psqlExe,
    ["-h", PG_HOST, "-p", String(PG_PORT), "-U", "postgres", "-d", "sanket_db", "-c", "CREATE EXTENSION IF NOT EXISTS vector;"],
    { cwd: ROOT_DIR }
  );
}

// A port can be open while PostgreSQL no longer answers (e.g. on Windows after the terminal
// that started it was killed, new server processes fail with 0xC0000142). Ask it properly.
function pgAnswers(pgBin) {
  const exe = path.join(pgBin, IS_WIN ? "pg_isready.exe" : "pg_isready");
  if (!fs.existsSync(exe)) return true; // cannot check (e.g. Docker): trust the open port
  const res = spawnSync(exe, ["-h", PG_HOST, "-p", String(PG_PORT), "-t", "5"], { stdio: "ignore" });
  return res.status === 0;
}

function killLocalPostgresOnPort() {
  if (!IS_WIN) return;
  const out = spawnSync("netstat", ["-ano", "-p", "TCP"], { encoding: "utf8" }).stdout || "";
  const pids = new Set();
  for (const line of out.split(/\r?\n/)) {
    const cols = line.trim().split(/\s+/);
    if (cols[1] && cols[1].endsWith(`:${PG_PORT}`) && cols[3] === "LISTENING") pids.add(cols[4]);
  }
  for (const pid of pids) {
    const info = spawnSync("tasklist", ["/FI", `PID eq ${pid}`, "/NH"], { encoding: "utf8" }).stdout || "";
    if (/postgres\.exe/i.test(info)) spawnSync("taskkill", ["/F", "/T", "/PID", pid], { stdio: "ignore" });
  }
}

async function ensureDatabase() {
  if (await isPortOpen(PG_HOST, PG_PORT)) {
    const bin = findLocalPostgresBinDir();
    if (!bin || pgAnswers(bin)) {
      logStep(`PostgreSQL already listening on ${PG_HOST}:${PG_PORT}.`);
      return;
    }
    logWarn(`PostgreSQL on ${PG_HOST}:${PG_PORT} is not answering; restarting the local server...`);
    if (fs.existsSync(path.join(PGDATA_DIR, "PG_VERSION"))) {
      spawnSync(path.join(bin, IS_WIN ? "pg_ctl.exe" : "pg_ctl"), ["-D", PGDATA_DIR, "-m", "immediate", "stop"], {
        stdio: "ignore",
      });
    }
    killLocalPostgresOnPort();
    await new Promise((r) => setTimeout(r, 1500));
  }

  if (tryDockerComposeUp()) {
    const ok = await waitForPort(PG_HOST, PG_PORT, 30000);
    if (ok) {
      logStep("Docker PostgreSQL + Redis are ready.");
      return;
    }
    logWarn("Docker Compose did not expose port 5433 in time; checking local PostgreSQL...");
  }

  const pgBin = findLocalPostgresBinDir();
  if (!pgBin) {
    throw new Error(
      `Nothing is listening on ${PG_HOST}:${PG_PORT}, Docker is unavailable, and PostgreSQL 16 binaries were not found.`
    );
  }

  localPgBinDir = pgBin;
  // Lets psycopg's pure-Python mode load this libpq when its compiled wheel is blocked
  // by Windows Application Control. Child processes inherit process.env.
  process.env.PATH = `${pgBin}${path.delimiter}${process.env.PATH || ""}`;
  fs.mkdirSync(STATE_DIR, { recursive: true });
  const initdbExe = path.join(pgBin, IS_WIN ? "initdb.exe" : "initdb");
  const pgCtlExe = path.join(pgBin, IS_WIN ? "pg_ctl.exe" : "pg_ctl");

  if (!fs.existsSync(path.join(PGDATA_DIR, "PG_VERSION"))) {
    logStep(`Initializing local PostgreSQL cluster at .sanket/pgdata...`);
    runChecked(
      initdbExe,
      ["-D", PGDATA_DIR, "-U", "postgres", "-A", "trust", "-E", "UTF8", "--locale=C"],
      { cwd: ROOT_DIR }
    );
  }

  const pidFile = path.join(PGDATA_DIR, "postmaster.pid");
  if (fs.existsSync(pidFile)) {
    fs.rmSync(pidFile, { force: true });
  }

  logStep(`Starting local PostgreSQL on ${PG_HOST}:${PG_PORT}...`);
  // Detached (own hidden console on Windows): the server must not depend on this terminal,
  // or its new backend processes fail to start once the terminal is closed.
  const startRes = await new Promise((resolve) => {
    const child = spawn(pgCtlExe, ["-D", PGDATA_DIR, "-l", PGLOG_FILE, "-o", `-p ${PG_PORT}`, "-w", "start"], {
      stdio: "ignore",
      cwd: ROOT_DIR,
      detached: IS_WIN,
      windowsHide: true,
    });
    child.on("exit", (code) => resolve({ status: code }));
    child.on("error", () => resolve({ status: 1 }));
  });
  // pg_ctl can report failure while crash recovery finishes in the background; what matters
  // is whether the server ends up answering.
  const listening = await waitForPort(PG_HOST, PG_PORT, 15000);
  if (!listening || !pgAnswers(pgBin)) {
    throw new Error(
      `Failed to start local PostgreSQL (pg_ctl exit ${startRes.status}). Check ${PGLOG_FILE}.`
    );
  }
  if (startRes.status !== 0) {
    logWarn(`pg_ctl reported exit ${startRes.status}, but PostgreSQL is answering; continuing.`);
  }
  startedLocalPg = true;

  provisionLocalPostgresRoles(pgBin);
  logStep("Local PostgreSQL + pgvector is ready.");
}

function ensureSchemaAndSeed(configuredDatabase) {
  logStep("Verifying database schema (alembic upgrade head)...");
  // "python -m" rather than the alembic.exe/pytest.exe/uvicorn.exe shims: Windows
  // Application Control (Smart App Control, WDAC) blocks those unsigned launchers.
  runChecked(VENV_PYTHON, ["-m", "alembic", "upgrade", "head"], { cwd: BACKEND_DIR });

  if (configuredDatabase && !FORCE_SEED && !RUN_TESTS) {
    logStep("Ensuring department and location reference data...");
    runChecked(VENV_PYTHON, ["-m", "scripts.seed_db"], { cwd: BACKEND_DIR });
    return;
  }

  const countScript = `
from sqlalchemy import text
from app.core.db import get_engine
with get_engine().connect() as conn:
    print(conn.execute(text("SELECT count(*) FROM grievances")).scalar() or 0)
`;
  const countRes = runChecked(VENV_PYTHON, ["-c", countScript], {
    cwd: BACKEND_DIR,
    encoding: "utf-8",
    stdio: ["ignore", "pipe", "inherit"],
  });
  const count = Number((countRes.stdout || "0").trim());

  if (FORCE_SEED || count === 0) {
    logStep(
      count === 0
        ? "Database is empty — seeding demo dataset (~3s)..."
        : "Re-seeding demo dataset (--seed)..."
    );
    runChecked(VENV_PYTHON, ["-m", "scripts.seed_demo"], { cwd: BACKEND_DIR });
  } else {
    logStep(`Database already has ${count} grievances (pass --seed to reset).`);
  }
}

function runTestSuite() {
  logStep("Running backend pytest suite...");
  runChecked(VENV_PYTHON, ["-m", "pytest", "-v"], { cwd: BACKEND_DIR });
  logStep("Running frontend TypeScript typecheck...");
  runNpmSync(["run", "typecheck"], FRONTEND_DIR);
  logStep("All checks passed.");
}

function killChildTree(child) {
  if (!child || child.exitCode !== null || child.killed) {
    return;
  }
  if (IS_WIN && child.pid) {
    spawnSync("taskkill", ["/PID", String(child.pid), "/T", "/F"], {
      stdio: "ignore",
    });
  } else {
    child.kill("SIGTERM");
  }
}

function shutdown(exitCode = 0) {
  if (shuttingDown) {
    return;
  }
  shuttingDown = true;
  console.log("");
  logStep("Stopping SANKET services...");

  for (const child of activeChildren) {
    killChildTree(child);
  }

  if (startedLocalPg && localPgBinDir) {
    const pgCtlExe = path.join(localPgBinDir, IS_WIN ? "pg_ctl.exe" : "pg_ctl");
    logStep("Stopping local PostgreSQL cluster...");
    spawnSync(pgCtlExe, ["-D", PGDATA_DIR, "-m", "fast", "stop"], {
      stdio: "ignore",
      cwd: ROOT_DIR,
    });
  }

  process.exit(exitCode);
}

function openUrlInBrowser(url) {
  if (IS_WIN) {
    spawn("cmd.exe", ["/d", "/s", "/c", "start", "", url], {
      detached: true,
      stdio: "ignore",
    }).unref();
  } else if (process.platform === "darwin") {
    spawn("open", [url], { detached: true, stdio: "ignore" }).unref();
  } else {
    spawn("xdg-open", [url], { detached: true, stdio: "ignore" }).unref();
  }
}

async function startServices() {
  if (await isPortOpen("127.0.0.1", API_PORT)) {
    throw new Error(`Port ${API_PORT} is already in use. Stop the existing backend process and retry.`);
  }
  if ((await isPortOpen("127.0.0.1", WEB_PORT)) || (await isPortOpen("::1", WEB_PORT))) {
    throw new Error(
      `Port ${WEB_PORT} is already in use. Stop that process, or pick another port, e.g. ` +
        `SANKET_WEB_PORT=3100 npm start (PowerShell: $env:SANKET_WEB_PORT=3100; npm start).`
    );
  }
  // The API's CORS allow-list must include the port the UI is served on.
  process.env.FRONTEND_ORIGIN = `http://localhost:${WEB_PORT}`;
  if (API_PORT !== 8001) process.env.VITE_API_BASE_URL ??= `http://127.0.0.1:${API_PORT}`;

  process.on("SIGINT", () => shutdown(0));
  process.on("SIGTERM", () => shutdown(0));

  logStep(`Starting FastAPI backend on http://localhost:${API_PORT} ...`);
  const apiChild = spawnPrefixed(
    "api",
    "36",
    VENV_PYTHON,
    [
      "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", String(API_PORT),
      // Development: SANKET_API_RELOAD=1 restarts the API when backend code changes.
      ...(process.env.SANKET_API_RELOAD === "1" ? ["--reload", "--reload-dir", "app"] : []),
    ],
    BACKEND_DIR
  );

  logStep(`Starting React + Vite frontend on http://localhost:${WEB_PORT} ...`);
  const viteCli = path.join(FRONTEND_DIR, "node_modules", "vite", "bin", "vite.js");
  const webCmd = fs.existsSync(viteCli)
    ? process.execPath
    : IS_WIN
      ? "cmd.exe"
      : "npm";
  const webArgs = fs.existsSync(viteCli)
    ? [viteCli, "--port", String(WEB_PORT), "--strictPort"]
    : IS_WIN
      ? ["/d", "/s", "/c", "npm", "run", "dev"]
      : ["run", "dev"];
  const webChild = spawnPrefixed("web", "32", webCmd, webArgs, FRONTEND_DIR);

  apiChild.on("exit", (code) => {
    if (!shuttingDown) {
      logErr(`Backend exited unexpectedly with code ${code}.`);
      shutdown(code ?? 1);
    }
  });
  webChild.on("exit", (code) => {
    if (!shuttingDown) {
      logErr(`Frontend exited unexpectedly with code ${code}.`);
      shutdown(code ?? 1);
    }
  });

  const [apiReady, webReady] = await Promise.all([
    waitForHttp(`http://127.0.0.1:${API_PORT}/health`, 45000),
    waitForHttp(`http://localhost:${WEB_PORT}`, 90000),
  ]);

  if (shuttingDown) {
    return;
  }

  if (!apiReady || !webReady) {
    logWarn(
      `Services started (apiReady=${apiReady}, webReady=${webReady}). Check logs above if a route is still warming up.`
    );
  } else {
    console.log("");
    console.log("\x1b[32m================================================================\x1b[0m");
    console.log("\x1b[1m  SANKET is running!\x1b[0m");
    console.log(`  Frontend UI : http://localhost:${WEB_PORT}`);
    console.log(`  Backend API : http://localhost:${API_PORT}`);
    console.log(`  API Docs    : http://localhost:${API_PORT}/docs`);
    console.log("  Press Ctrl+C to stop all services.");
    console.log("\x1b[32m================================================================\x1b[0m");
    console.log("");

    if (OPEN_BROWSER) {
      openUrlInBrowser(`http://localhost:${WEB_PORT}`);
    }
  }
}

async function main() {
  ensureEnvFiles();
  ensureDependencies();
  loadProjectDatabase();
  const configuredDatabase = Boolean(process.env.DATABASE_URL);
  if (configuredDatabase) {
    logStep("Using the configured PostgreSQL database.");
  } else {
    await ensureDatabase();
  }
  ensureSchemaAndSeed(configuredDatabase);

  if (SEED_ONLY) {
    logStep("Seed complete (--seed-only).");
    shutdown(0);
    return;
  }

  if (RUN_TESTS) {
    runTestSuite();
    shutdown(0);
    return;
  }

  await startServices();
}

main().catch((err) => {
  logErr(err instanceof Error ? err.message : String(err));
  shutdown(1);
});
