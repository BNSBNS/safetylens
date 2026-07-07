// Client-side API helpers. The browser talks ONLY to our own /api/* (proxied to
// the FastAPI backend by next.config.js). The backend holds the Roboflow key and
// enforces auth — there is no key in this bundle and no direct Roboflow call.

const REQUEST_TIMEOUT_MS = 10000;

// Did this frame get sampled into the dataset by the active-learning Dataset
// Upload block? Heuristic over the message text.
export function wasSampled(uploadMessage) {
  if (!uploadMessage) return false;
  const text = Array.isArray(uploadMessage)
    ? uploadMessage.join(' ')
    : typeof uploadMessage === 'string'
    ? uploadMessage
    : JSON.stringify(uploadMessage);
  return /upload|scheduled|registered|success|added/i.test(text)
      && !/\bnot\b|skip|limit|fail|error/i.test(text);
}

function httpErrorMessage(status) {
  if (status === 401) return 'Session expired — please sign in again.';
  if (status === 403) return 'Not authorized for this action.';
  if (status === 404) return 'Workflow/workspace not found — check the backend config.';
  if (status === 429) return 'Rate limited — lower the poll rate.';
  if (status >= 500)  return 'Backend/upstream error — see the API logs.';
  return `Unexpected response (HTTP ${status}).`;
}

// Returns null (video not ready), a success object, or a fail object with a
// classified `error`. Never swallows a failure into a silent empty array.
export async function runInference(
  videoElement,
  { version = 1, mode = 'cloud', siteId = 'site-default', cameraId = 'cam-1', zoneName = null } = {},
) {
  if (!videoElement || videoElement.readyState < 2) return null;

  const canvas = document.createElement('canvas');
  canvas.width  = videoElement.videoWidth;
  canvas.height = videoElement.videoHeight;
  canvas.getContext('2d').drawImage(videoElement, 0, 0);
  const base64 = canvas.toDataURL('image/jpeg', 0.7).split(',')[1];

  const fail = (error) => ({
    predictions: [], uploadMessage: null,
    frameWidth: canvas.width, frameHeight: canvas.height, error, latencyMs: null,
  });

  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);
  try {
    const res = await fetch('/api/infer', {
      method:  'POST',
      headers: { 'Content-Type': 'application/json' },
      body:    JSON.stringify({ image: base64, mode, version, site_id: siteId, camera_id: cameraId, ...(zoneName && { zone_name: zoneName }) }),
      signal:  controller.signal,
    });

    let data = null;
    try { data = await res.json(); } catch { /* non-JSON handled below */ }

    if (!res.ok) {
      const message = data?.error || httpErrorMessage(res.status);
      // 'auth' lets the UI bounce to /login; other types render as a red banner.
      const type = res.status === 401 ? 'auth' : 'http';
      return fail({ type, status: res.status, message });
    }

    return {
      predictions:       data?.predictions ?? [],
      uploadMessage:     data?.upload_message ?? null,
      complianceSummary: data?.compliance_summary ?? null,
      frameWidth:   canvas.width,
      frameHeight:  canvas.height,
      error:        null,
      latencyMs:    data?._latencyMs ?? null,
      servedBy:     data?._servedBy ?? null, // 'local' | 'cloud' | 'cloud-fallback'
    };
  } catch (err) {
    if (err.name === 'AbortError') {
      return fail({ type: 'timeout', message: `Inference timed out (>${REQUEST_TIMEOUT_MS / 1000}s).` });
    }
    return fail({ type: 'network', message: 'Could not reach the API — is the backend running?' });
  } finally {
    clearTimeout(timeout);
  }
}

// Fire-and-forget: report a confirmed violation to the backend action loop.
export async function reportViolation(payload) {
  try {
    await fetch('/api/alert', {
      method:  'POST',
      headers: { 'Content-Type': 'application/json' },
      body:    JSON.stringify(payload),
    });
  } catch (err) {
    console.warn('[SafetyLens] Could not report violation:', err);
  }
}

// --- Auth + config --------------------------------------------------------------
export async function getMe() {
  const res = await fetch('/api/auth/me');
  return res.ok ? res.json() : null;
}

export async function logout() {
  try { await fetch('/api/auth/logout', { method: 'POST' }); } catch { /* ignore */ }
}

export async function getConfig(siteId = 'site-default') {
  const res = await fetch(`/api/config?site_id=${encodeURIComponent(siteId)}`);
  return res.ok ? res.json() : null;
}

export async function getMeta() {
  const res = await fetch('/api/meta');
  return res.ok ? res.json() : { v2_available: false };
}

export async function putConfig(body) {
  const res = await fetch('/api/config', {
    method:  'PUT',
    headers: { 'Content-Type': 'application/json' },
    body:    JSON.stringify(body),
  });
  return res.ok ? res.json() : null;
}

// --- Fleet (the /fleet admin page) ------------------------------------------------
export async function getFleetEdge() {
  const res = await fetch('/api/fleet/edge');
  return res.ok ? res.json() : null;
}

export async function getFleetHeartbeats(limit = 60) {
  const res = await fetch(`/api/fleet/heartbeats?limit=${limit}`);
  return res.ok ? res.json() : [];
}

export async function getEvalSummary(siteId = 'site-default') {
  const res = await fetch(`/api/fleet/eval?site_id=${encodeURIComponent(siteId)}`);
  return res.ok ? res.json() : null;
}

export async function promoteVersion(siteId, version) {
  const res = await fetch('/api/fleet/promote', {
    method:  'POST',
    headers: { 'Content-Type': 'application/json' },
    body:    JSON.stringify({ site_id: siteId, version }),
  });
  return res.ok ? res.json() : null;
}

export async function preloadModel(modelId) {
  const res = await fetch('/api/fleet/models/preload', {
    method:  'POST',
    headers: { 'Content-Type': 'application/json' },
    body:    JSON.stringify({ model_id: modelId }),
  });
  let data = null;
  try { data = await res.json(); } catch { /* keep null */ }
  return { ok: res.ok, data };
}

export async function getFleetModels() {
  const res = await fetch('/api/fleet/models');
  return res.ok ? res.json() : null;
}
