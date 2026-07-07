# SafetyLens

Real-time PPE (hard-hat) compliance monitor built on **Roboflow Workflows**. Two projects share
this repo:

- **Full-stack app** (`backend/` + `frontend/`) — webcam frames → a **FastAPI** backend → a
  Roboflow Workflow for object detection → bounding boxes + a debounced compliance banner in a
  **Next.js** dashboard. Plain JS + Python. *(This README.)*
- **Headless POC** (`fde_poc/`) — a minimal OpenCV client that exercises the same Workflow and its
  custom **PPE Compliance Verdict** block directly, with per-frame zone parameters and a CSV shift
  report. See [fde_poc/README.md](fde_poc/README.md).

Features of the full-stack app beyond the basic detection loop:

- **Cloud ↔ Local deployment toggle** — the same Workflow runs on Roboflow's hosted API or a
  local Docker inference server (`localhost:9001`), for sites that can't use the cloud.
- **Active learning** — the Workflow samples real deployment frames back into the dataset
  (server-side Dataset Upload block); the app surfaces a "Frames sampled" counter.
  Label → retrain → compare via the **v1 ↔ v2** toggle.
- **Server-side key handling & auth** — the Roboflow key never reaches the browser; user-account
  auth (HttpOnly JWT cookie), central per-site config, rate-limited inference endpoint, validated
  alert payloads, classified errors (no silent failures), structured logs tagged with
  `site_id`/`camera_id`.
- **Fleet ops** — a `/fleet` admin console: edge-box heartbeat/liveness (30 s probes, webhook
  down-alerts, GPU/VRAM telemetry), shadow v1↔v2 evaluation on live traffic with one-click
  promote/rollback, versioned pull-based config, model pre-warming via the local server's
  `/model/add`, and automatic serverless fallback when the edge box dies.

## Architecture

```
                 ┌────────────────────── SafetyLens ───────────────────────┐
 Operator/Admin  │  Next.js frontend :3000        FastAPI backend :8000    │   Alert webhook
 (browser) ─────▶│  /  /login  /fleet  ─/api/*──▶ auth·infer·alert·config  │──▶ (optional)
                 │  (same-origin rewrite)         fleet · heartbeat loop   │
                 │                                SQLite ▪ ROBOFLOW_API_KEY│
                 └────────────────────────────┬─────────────┬──────────────┘
                            /infer/workflows/…│             │ /infer/workflows/… +
                                              ▼             ▼ /info /model/registry /model/add
                              Roboflow cloud (serverless)  Roboflow Inference Server
                              + dataset / annotation       (local Docker :9001, GPU)
```

The browser never talks to Roboflow directly and never sees the key. The backend resolves
cloud-vs-local per site, can fall back local→cloud per frame, and probes the local box every 30 s.

**Backend (`backend/app/`)** — FastAPI, SQLite via SQLModel:

| Module | Responsibility |
|---|---|
| `main.py` | App wiring: CORS, rate-limit handler, routers, lifespan (DB init + heartbeat task), `/api/health`, `/api/meta` |
| `settings.py` | Typed env schema (pydantic-settings); fails fast on missing secrets |
| `db.py` | Engine + `init_db` (create_all + SQLite column migration) + session dependency |
| `models.py` | `User`, `SiteConfig`, `Heartbeat`, `EvalRecord` |
| `security.py` | bcrypt hashing, JWT cookie mint/verify, `get_current_user` / `require_admin` |
| `ratelimit.py` | Per-IP slowapi `Limiter` (infer 10/s, login 10/min) |
| `logging_util.py` | One-line JSON `log_event` |
| `roboflow.py` | Inference client: host/workflow resolution, local→cloud fallback, `_servedBy` tag |
| `monitor.py` | `probe_edge` + 30 s `heartbeat_loop` → rows + `edge_down`/`edge_up` webhook |
| `routers/auth.py` | Register / login (rate-limited) / logout / me; first user = admin |
| `routers/infer.py` | `/api/infer`: per-site config, shadow A/B → `EvalRecord`, structured log |
| `routers/alert.py` | `/api/alert`: whitelisted payload → log + webhook |
| `routers/config.py` | `GET` (any user) / `PUT` (admin; bumps `config_version`) |
| `routers/fleet.py` | `/api/fleet/*`: edge probe, heartbeats, eval summary, model registry/preload, promote |
| `workflow_blocks/ppe_compliance_verdict.py` | Custom Roboflow Workflow block (Dynamic Python): detections → structured compliance verdict + severity + person count |

**Frontend (`frontend/`)** — Next.js App Router, plain JS, inline styles:

| Module | Responsibility |
|---|---|
| `middleware.js` / `next.config.js` | Cookie-presence page gate / `/api/*` rewrite to the backend |
| `app/page.jsx` | Dashboard: auth gate, 60 s config pull (applies on `config_version` change), violation action loop, panel fan-out |
| `app/fleet/page.jsx` | Admin fleet console: edge health, shadow-eval table, promote/rollback, model preload |
| `app/login/page.jsx` | Login / register |
| `hooks/useInference.js` | Frame poll loop with in-flight guard; accumulates fps/latency/error telemetry |
| `hooks/useStableStatus.js` | 3-consecutive-frame debounce of the compliance banner |
| `hooks/useComplianceLog.js` | Rolling event log + per-version confidence stats |
| `components/` | `VideoFeed` (webcam + mirrored overlay), `ComplianceStatus`, `DeploymentToggle` (+reachability dot), `Telemetry` (+served-by badge), `ViolationLog`, `ModelStats` (v1/v2) |
| `lib/api.js` | All `/api` fetch helpers; classified errors (`http`/`auth`/`timeout`/`network`) |
| `lib/compliance.js` | `VIOLATION_CLASS = 'no-hat'` + `hasViolation` — the UI's single source of truth |
| `lib/alert.js` | Web-Audio beep + desktop notification (best-effort) |

## Quick start

Two processes. **Backend** (Python 3.12):

```powershell
cd backend
pip install -r requirements.txt
copy .env.example .env      # fill in ROBOFLOW_API_KEY / WORKSPACE / WORKFLOW_ID, set SECRET_KEY
python seed.py              # seed a default admin user
uvicorn app.main:app --reload --port 8000
```

**Frontend** (Node 20):

```powershell
cd frontend
npm install
npm run dev                 # http://localhost:3000  (proxies /api → :8000)
```

Open http://localhost:3000, sign in, allow the camera.

**Docker** (one command, needs Docker Desktop):

```powershell
copy backend\.env.example backend\.env   # fill in secrets
docker compose up --build               # backend :8000 + frontend :3000
```

**Tests** (28 tests: prediction parsing, compliance block logic, auth):

```powershell
cd backend
pytest tests/ -v
```

## Configuration

- **`backend/.env`** (server-only, gitignored) — the secret and defaults. See `backend/.env.example`.
  Nothing here ships to the browser.
- **`frontend`** — optional `NEXT_PUBLIC_SITE_ID`, `NEXT_PUBLIC_LOCAL_INFERENCE_URL`, and
  `BACKEND_ORIGIN` (defaults: `site-default`, `http://localhost:9001`, `http://localhost:8000`).
- **Per-site config** (confidence threshold, camera, deployment mode, workflow/workspace,
  shadow-eval + cloud-fallback toggles, `config_version`) lives in the DB and is editable by an
  admin via `PUT /api/config`; dashboards re-poll it every 60 s and apply on version change.
  (Alert webhook is global via `ALERT_WEBHOOK_URL`.)

## Trying the Local (Docker) half

The Cloud/Local toggle's "Local" mode points at a Roboflow inference server you run yourself —
a Docker container on `:9001` (needs Docker Desktop):

```powershell
pip install -U inference-cli ; inference server start
# equivalently: docker run -p 9001:9001 roboflow/roboflow-inference-server-cpu   # or ...-gpu
```

The status dot in the **Deployment** panel turns green when that server is reachable. In Local mode
*inference runs on-prem*; the only thing sent to the cloud is the new sampled images for annotation.
Fully offline sites would need a no-upload Workflow variant.
