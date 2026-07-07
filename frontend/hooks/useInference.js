import { useEffect, useRef, useState } from 'react';
import { runInference, wasSampled } from '@/lib/api';

const DEFAULT_INTERVAL_MS = 400; // ~2.5fps; raise it to send fewer frames (lower cost)

const EMPTY_METRICS = { requests: 0, errors: 0, lastLatencyMs: null, avgLatencyMs: null, fps: 0 };

// Polls /api/infer on an interval. `activeVersion`/`deploymentMode`/`siteId`/
// `cameraId` are sent to the backend, which resolves host + workflow per site.
// `enabled` gates the loop so polling only starts once the user is authenticated.
// `intervalMs` controls send frequency — the client-side cost lever (fewer sends
// = fewer inference calls AND fewer active-learning uploads).
export function useInference(
  videoRef,
  { activeVersion = 1, deploymentMode = 'cloud', siteId = 'site-default', cameraId = 'cam-1', zoneName = null, enabled = true, intervalMs = DEFAULT_INTERVAL_MS } = {},
) {
  const [result, setResult] = useState({
    predictions: [], uploadMessage: null, complianceSummary: null, framesSampled: 0,
    frameWidth: 0, frameHeight: 0, error: null, metrics: EMPTY_METRICS,
  });
  const inFlight = useRef(false);
  const sampledCount = useRef(0);
  const tele = useRef({ requests: 0, errors: 0, totalLatency: 0, latencySamples: 0, lastTickAt: 0, fps: 0 });

  useEffect(() => {
    if (!videoRef || !enabled) return;

    const interval = setInterval(async () => {
      if (inFlight.current) return; // skip if the previous request hasn't returned
      inFlight.current = true;
      try {
        const data = await runInference(videoRef.current, {
          version: activeVersion, mode: deploymentMode, siteId, cameraId, zoneName,
        });
        if (!data) return;

        if (wasSampled(data.uploadMessage)) sampledCount.current += 1;

        const t = tele.current;
        t.requests += 1;
        if (data.error) t.errors += 1;
        if (data.latencyMs) { t.totalLatency += data.latencyMs; t.latencySamples += 1; }
        const now = performance.now();
        if (t.lastTickAt) t.fps = 1000 / (now - t.lastTickAt);
        t.lastTickAt = now;

        setResult({
          ...data,
          framesSampled: sampledCount.current,
          metrics: {
            requests:      t.requests,
            errors:        t.errors,
            lastLatencyMs: data.latencyMs ?? null,
            avgLatencyMs:  t.latencySamples ? Math.round(t.totalLatency / t.latencySamples) : null,
            fps:           Number(t.fps.toFixed(1)),
          },
        });
      } finally {
        inFlight.current = false;
      }
    }, intervalMs);

    return () => clearInterval(interval);
  }, [videoRef, activeVersion, deploymentMode, siteId, cameraId, zoneName, enabled, intervalMs]);

  return result;
}
