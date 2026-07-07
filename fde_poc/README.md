# SafetyLens POC — headless workflow client

Minimal Python client for the SafetyLens Roboflow Workflow. OpenCV grabs webcam/RTSP frames,
`InferenceHTTPClient.run_workflow` sends them to either a **local Docker inference server** or the
**serverless cloud** (one URL change), and the workflow's custom **PPE Compliance Verdict** block
returns a structured verdict that fans out to three sinks: an annotated OpenCV window, a live
terminal status line, and a `compliance_log.csv` shift report.

Where the full-stack app (`../backend` + `../frontend`) is the product-shaped deployment, this POC
is the workflow-development harness: it exercises the custom block directly, passing zone
parameters (`zone_name`, `zone_risk_level`, `confidence_threshold`) into the workflow per frame.

## Files

| File | Responsibility |
|---|---|
| `main.py` | Capture loop: camera → `run_workflow` (with zone params) → sinks, FPS-throttled |
| `sink.py` | Result parsing (`extract_predictions` / `extract_compliance`, flat or wrapped) + the three sinks |
| `clear_event_id.py` | One-off utility: bulk-delete Roboflow vision-AI events (credentials from `.env`) |
| `Dockerfile` | Containerized run (`python main.py`) |

## Run

```powershell
pip install -r requirements.txt
copy .env.example .env      # fill in ROBOFLOW_API_KEY / WORKSPACE / WORKFLOW_ID
python main.py              # Ctrl-C to stop; first frame may take 30-60 s while the model loads
```

`main.py` points at the local inference server by default (`ROBOFLOW_API_URL_LOCAL`); start one with
`inference server start` (or `docker run -p 9001:9001 roboflow/roboflow-inference-server-gpu`).
Switch the `SERVER_URL` assignment in `main.py` to `ROBOFLOW_API_URL` for the serverless cloud.

Observed throughput: local Docker ≈ 600 ms/frame (~1.5 fps); serverless ≈ 2–6 s/frame.

## Output

- **Window** — the workflow's own annotated `output_image` (boxes, labels, zone polygons).
- **Terminal** — one line per frame: verdict (`compliant` / `VIOLATION` / `no_person`), severity,
  compliance rate, fps, sink interval.
- **`compliance_log.csv`** — one row per frame with verdict + metrics (regenerated locally;
  gitignored).
