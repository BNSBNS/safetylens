'use client';
import { useRef, useEffect, useState, useMemo, useCallback } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { VideoFeed }        from '@/components/VideoFeed';
import { ComplianceStatus } from '@/components/ComplianceStatus';
import { ViolationLog }     from '@/components/ViolationLog';
import { ModelStats }       from '@/components/ModelStats';
import { DeploymentToggle } from '@/components/DeploymentToggle';
import { Telemetry }        from '@/components/Telemetry';
import { useInference }     from '@/hooks/useInference';
import { useComplianceLog } from '@/hooks/useComplianceLog';
import { useStableStatus }  from '@/hooks/useStableStatus';
import { reportViolation, getMe, getConfig, getMeta, logout } from '@/lib/api';
import { playAlert, requestAlertPermission } from '@/lib/alert';

const SITE_ID = process.env.NEXT_PUBLIC_SITE_ID || 'site-default';
const ZONE_NAME = process.env.NEXT_PUBLIC_ZONE_NAME || null;

export default function Dashboard() {
  const router = useRouter();
  const videoRef = useRef(null);

  const [user, setUser]                     = useState(null);
  const [ready, setReady]                   = useState(false);
  const [deploymentMode, setDeploymentMode] = useState('local'); // 'cloud' | 'local'
  const [minConfidence, setMinConfidence]   = useState(0.4);     // client-side display gate
  const [intervalMs, setIntervalMs]         = useState(30000);     // send frequency (cost lever)
  const [cameraId, setCameraId]             = useState('cam-1');
  const [v2Available, setV2Available]       = useState(false);
  const [configVersion, setConfigVersion]   = useState(null);

  const { log, stats, addEntry, setActiveVersion } = useComplianceLog();

  const applyConfig = useCallback((cfg) => {
    if (typeof cfg.confidence_threshold === 'number') setMinConfidence(cfg.confidence_threshold);
    if (cfg.camera_id) setCameraId(cfg.camera_id);
    if (cfg.deployment_mode) setDeploymentMode(cfg.deployment_mode);
    setConfigVersion(cfg.config_version ?? null);
  }, []);

  // Auth gate + initial central-config / capabilities load.
  useEffect(() => {
    let active = true;
    (async () => {
      const me = await getMe();
      if (!active) return;
      if (!me) { router.replace('/login'); return; }
      setUser(me);

      const [cfg, meta] = await Promise.all([getConfig(SITE_ID), getMeta()]);
      if (!active) return;
      if (cfg) applyConfig(cfg);
      setV2Available(Boolean(meta?.v2_available));
      setReady(true);
    })();
    return () => { active = false; };
  }, [router, applyConfig]);

  // Pull-based config: re-poll the central config and apply only when its version
  // changed (a promote/threshold change rolls out without redeploys — and without
  // clobbering local tweaks on every tick).
  useEffect(() => {
    if (!ready) return;
    const interval = setInterval(async () => {
      const cfg = await getConfig(SITE_ID);
      if (cfg && cfg.config_version !== configVersion) applyConfig(cfg);
    }, 60000);
    return () => clearInterval(interval);
  }, [ready, configVersion, applyConfig]);

  const raw = useInference(videoRef, {
    activeVersion: stats.activeVersion,
    deploymentMode,
    siteId: SITE_ID,
    cameraId,
    zoneName: ZONE_NAME,
    enabled: ready,
    intervalMs,
  });
  const { frameWidth, frameHeight, framesSampled, error, metrics, complianceSummary } = raw;

  // A 401 from the API means the session lapsed — bounce to login.
  useEffect(() => {
    if (error?.type === 'auth') router.replace('/login');
  }, [error, router]);

  // Client-side confidence gate: hide low-confidence detections from the overlay,
  // the banner, and the log. The initial value comes from central config.
  const predictions = useMemo(
    () => (raw.predictions || []).filter((p) => p.confidence >= minConfidence),
    [raw.predictions, minConfidence],
  );

  const status = useStableStatus(predictions);

  const addEntryRef = useRef(addEntry);
  addEntryRef.current = addEntry;
  useEffect(() => {
    if (predictions.length) addEntryRef.current(predictions, complianceSummary);
  }, [predictions, complianceSummary]);

  useEffect(() => { requestAlertPermission(); }, []);

  // Action loop: on the transition INTO a confirmed violation, report it to the
  // backend (log/webhook) AND give local feedback (beep + desktop notification).
  const prevStatus = useRef('none');
  const csRef = useRef(complianceSummary);
  csRef.current = complianceSummary;
  useEffect(() => {
    if (status === 'violation' && prevStatus.current !== 'violation') {
      const { severity = 'medium', zone_name: zoneName, shift_id = null } = csRef.current || {};
      reportViolation({
        type: 'ppe_violation',
        at: new Date().toISOString(),
        mode: deploymentMode,
        version: stats.activeVersion,
        site_id: SITE_ID,
        camera_id: cameraId,
        severity,
        zone_name: zoneName,
        shift_id,
      });
      playAlert(severity, zoneName);
    }
    prevStatus.current = status;
  }, [status, deploymentMode, stats.activeVersion, cameraId]);

  function handleSwitchVersion() {
    if (!v2Available) return;
    setActiveVersion(stats.activeVersion === 1 ? 2 : 1);
  }

  async function handleLogout() {
    await logout();
    router.replace('/login');
  }

  return (
    <div style={{ minHeight: '100vh', padding: '1.25rem' }}>
      {/* Header + controls */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', flexWrap: 'wrap', gap: '0.75rem', marginBottom: '0.75rem' }}>
        <div>
          <h1 style={{ margin: '0 0 0.1rem', fontSize: '1.35rem' }}>SafetyLens</h1>
          <p style={{ margin: 0, color: '#6b7280', fontSize: '0.85rem' }}>
            Real-time PPE compliance monitor — powered by Roboflow Workflows
          </p>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', fontSize: '0.8rem', color: '#374151' }}>
          <label style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }}>
            Show ≥ <strong>{Math.round(minConfidence * 100)}%</strong>
            <input
              type="range" min="0" max="0.95" step="0.05" value={minConfidence}
              onChange={(e) => setMinConfidence(Number(e.target.value))}
              style={{ width: '130px' }}
            />
          </label>
          <label style={{ display: 'flex', alignItems: 'center', gap: '0.4rem' }} title="How often a frame is sent for inference + active-learning. Higher = lower cost.">
            Sample every
            <select
              value={intervalMs}
              onChange={(e) => setIntervalMs(Number(e.target.value))}
              style={{ fontSize: '0.75rem', padding: '3px 4px', borderRadius: '4px' }}
            >
              <option value={400}>0.4s (max)</option>
              <option value={1000}>1s</option>
              <option value={3000}>3s</option>
              <option value={10000}>10s</option>
              <option value={30000}>30s (low cost)</option>
            </select>
          </label>
          <button
            onClick={() => { playAlert(); reportViolation({ type: 'test_alert', at: new Date().toISOString(), site_id: SITE_ID, camera_id: cameraId }); }}
            style={btnStyle}
          >
            🔔 Test alert
          </button>
          {configVersion != null && (
            <span style={{ color: '#9ca3af' }} title="Central config version applied by this device">
              config v{configVersion}
            </span>
          )}
          {user?.is_admin && <Link href="/fleet" style={{ color: '#374151' }}>Fleet →</Link>}
          {user && <span style={{ color: '#9ca3af' }}>{user.username}</span>}
          <button onClick={handleLogout} style={btnStyle}>Sign out</button>
        </div>
      </div>

      {error && error.type !== 'auth' && (
        <div style={{
          marginBottom: '0.75rem',
          padding:      '0.75rem 1rem',
          borderRadius: '8px',
          background:   '#fef2f2',
          border:       '1px solid #ef4444',
          color:        '#991b1b',
          fontSize:     '0.85rem',
        }}>
          <strong>Inference error ({error.type}{error.status ? ` ${error.status}` : ''}):</strong> {error.message}
        </div>
      )}

      <div style={{ marginBottom: '0.75rem' }}>
        <ComplianceStatus status={status} complianceSummary={complianceSummary} />
      </div>

      <div style={{ display: 'flex', gap: '1rem', alignItems: 'flex-start', flexWrap: 'wrap' }}>
        <VideoFeed
          videoRef={videoRef}
          predictions={predictions}
          frameWidth={frameWidth}
          frameHeight={frameHeight}
        />
        <DeploymentToggle deploymentMode={deploymentMode} onChange={setDeploymentMode} />
        <Telemetry deploymentMode={deploymentMode} metrics={metrics} servedBy={raw.servedBy} />
        <ViolationLog log={log} />
        <ModelStats
          stats={stats}
          framesSampled={framesSampled}
          v2Available={v2Available}
          onSwitchVersion={handleSwitchVersion}
        />
      </div>
    </div>
  );
}

const btnStyle = {
  fontSize:     '0.75rem',
  padding:      '5px 10px',
  borderRadius: '6px',
  border:       '1px solid #d1d5db',
  background:   'white',
  cursor:       'pointer',
};
