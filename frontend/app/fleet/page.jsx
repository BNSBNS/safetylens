'use client';
import { useEffect, useState, useCallback } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import {
  getMe, getMeta, getConfig, putConfig,
  getFleetEdge, getFleetHeartbeats, getEvalSummary, promoteVersion, preloadModel, getFleetModels,
} from '@/lib/api';

const SITE_ID = process.env.NEXT_PUBLIC_SITE_ID || 'site-default';
const POLL_MS = 10000;

// Admin fleet console: edge liveness, shadow-eval verdict, and the deploy levers
// (promote/rollback, model pre-warm, config toggles). The ops view; the dashboard
// stays the site view.
export default function Fleet() {
  const router = useRouter();
  const [edge, setEdge]             = useState(null);
  const [heartbeats, setHeartbeats] = useState([]);
  const [evalSummary, setEval]      = useState(null);
  const [config, setConfig]         = useState(null);
  const [models, setModels]         = useState([]);
  const [v2Available, setV2]        = useState(false);
  const [modelId, setModelId]       = useState('');
  const [message, setMessage]       = useState(null);

  const refresh = useCallback(async () => {
    const [e, hb, ev, cfg, reg] = await Promise.all([
      getFleetEdge(), getFleetHeartbeats(60), getEvalSummary(SITE_ID), getConfig(SITE_ID), getFleetModels(),
    ]);
    setEdge(e); setHeartbeats(hb); setEval(ev); setConfig(cfg); setModels(reg?.models ?? []);
  }, []);

  useEffect(() => {
    let active = true;
    (async () => {
      const me = await getMe();
      if (!active) return;
      if (!me) { router.replace('/login'); return; }
      if (!me.is_admin) { router.replace('/'); return; }
      setV2(Boolean((await getMeta())?.v2_available));
      refresh();
    })();
    const interval = setInterval(refresh, POLL_MS);
    return () => { active = false; clearInterval(interval); };
  }, [router, refresh]);

  async function toggle(field) {
    await putConfig({ site_id: SITE_ID, [field]: !config?.[field] });
    refresh();
  }

  async function promote(version) {
    await promoteVersion(SITE_ID, version);
    setMessage(`Site pointed at workflow v${version} — dashboards apply it on their next config poll.`);
    refresh();
  }

  async function handlePreload() {
    if (!modelId.trim()) return;
    setMessage(`Loading ${modelId} onto the edge box…`);
    const { ok, data } = await preloadModel(modelId.trim());
    setMessage(ok ? `Pre-warmed ${modelId} — weights are cached before any traffic hits them.`
                  : `Preload failed: ${data?.detail || 'see backend logs'}`);
    refresh();
  }

  return (
    <div style={{ minHeight: '100vh', padding: '1.25rem' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', marginBottom: '0.75rem' }}>
        <div>
          <h1 style={{ margin: '0 0 0.1rem', fontSize: '1.35rem' }}>Fleet</h1>
          <p style={{ margin: 0, color: '#6b7280', fontSize: '0.85rem' }}>
            Edge liveness · version evaluation · deployment — {SITE_ID}
          </p>
        </div>
        <Link href="/" style={{ fontSize: '0.85rem', color: '#374151' }}>← Dashboard</Link>
      </div>

      {message && (
        <div style={{ marginBottom: '0.75rem', padding: '0.6rem 1rem', borderRadius: '8px', background: '#eff6ff', border: '1px solid #bfdbfe', color: '#1e40af', fontSize: '0.85rem' }}>
          {message}
        </div>
      )}

      <div style={{ display: 'flex', gap: '1rem', alignItems: 'flex-start', flexWrap: 'wrap' }}>
        <EdgeCard edge={edge} heartbeats={heartbeats} />
        <EvalCard
          summary={evalSummary}
          config={config}
          v2Available={v2Available}
          onToggleShadow={() => toggle('shadow_enabled')}
          onPromote={promote}
        />
        <DeployCard edge={edge} config={config} models={models} modelId={modelId} setModelId={setModelId}
          onPreload={handlePreload} onToggleFallback={() => toggle('fallback_to_cloud')} />
      </div>
    </div>
  );
}

function EdgeCard({ edge, heartbeats }) {
  const up = edge?.status === 'up';
  const mb = (b) => (b != null ? `${Math.round(b / 1024 / 1024)} MB` : '—');
  const gpuPct = edge?.gpu_memory_total ? Math.round((edge.gpu_memory_used / edge.gpu_memory_total) * 100) : null;

  return (
    <Card title="EDGE BOX">
      <Row label="Status">
        <span style={{ color: up ? '#22c55e' : '#ef4444' }}>● {edge ? edge.status : '…'}</span>
      </Row>
      <Row label="Server">{edge?.server_name ? `${edge.server_name} v${edge.server_version}` : '—'}</Row>
      <Row label="Device">{edge?.uuid || '—'}</Row>
      <Row label="Models loaded">{edge?.models_loaded ?? '—'}</Row>
      <Row label="Probe latency">{edge?.latency_ms != null ? `${edge.latency_ms} ms` : '—'}</Row>
      <Row label="Last seen up">{edge?.last_seen ? new Date(edge.last_seen).toLocaleTimeString() : '—'}</Row>
      {gpuPct != null && (
        <div style={{ marginTop: '0.5rem' }}>
          <div style={{ fontSize: '0.75rem', color: '#6b7280', marginBottom: '2px' }}>
            GPU memory — {mb(edge.gpu_memory_used)} / {mb(edge.gpu_memory_total)}
          </div>
          <div style={{ height: '6px', background: '#e5e7eb', borderRadius: '3px' }}>
            <div style={{ width: `${gpuPct}%`, height: '100%', background: gpuPct > 85 ? '#ef4444' : '#22c55e', borderRadius: '3px' }} />
          </div>
        </div>
      )}
      <div style={{ marginTop: '0.6rem' }}>
        <div style={{ fontSize: '0.75rem', color: '#6b7280', marginBottom: '2px' }}>
          Heartbeats (every 30s, oldest → newest)
        </div>
        <div style={{ display: 'flex', gap: '2px', flexWrap: 'wrap' }}>
          {heartbeats.map((h) => (
            <span key={h.id} title={`${h.status} @ ${new Date(h.ts).toLocaleTimeString()}`}
              style={{ width: '8px', height: '14px', borderRadius: '2px', background: h.status === 'up' ? '#22c55e' : '#ef4444' }} />
          ))}
          {!heartbeats.length && <span style={{ fontSize: '0.75rem', color: '#9ca3af' }}>no data yet</span>}
        </div>
      </div>
    </Card>
  );
}

function EvalCard({ summary, config, v2Available, onToggleShadow, onPromote }) {
  const pct = (v) => (v != null ? `${Math.round(v * 100)}%` : '—');
  const ms = (v) => (v != null ? `${v} ms` : '—');
  const rows = [
    ['Frames',        (s) => s.requests],
    ['Latency p50',   (s) => ms(s.p50_latency_ms)],
    ['Latency p95',   (s) => ms(s.p95_latency_ms)],
    ['Avg detections',(s) => s.avg_detections ?? '—'],
    ['Violation rate',(s) => pct(s.violation_rate)],
  ];

  return (
    <Card title="VERSION EVALUATION (SHADOW A/B)">
      <Row label="Shadow mode">
        <button onClick={onToggleShadow} disabled={!v2Available} style={btnStyle}
          title={v2Available ? 'Run every frame through v1 AND v2' : 'Set ROBOFLOW_WORKFLOW_ID_V2 to enable'}>
          {config?.shadow_enabled ? 'ON — disable' : 'OFF — enable'}
        </button>
      </Row>
      <table style={{ width: '100%', fontSize: '0.85rem', marginTop: '0.5rem', borderCollapse: 'collapse' }}>
        <thead>
          <tr style={{ color: '#6b7280', textAlign: 'right' }}>
            <th style={{ textAlign: 'left', fontWeight: 'normal' }}></th><th>v1</th><th>v2</th>
          </tr>
        </thead>
        <tbody>
          {rows.map(([label, pick]) => (
            <tr key={label}>
              <td style={{ color: '#6b7280', padding: '2px 0' }}>{label}</td>
              <td style={{ textAlign: 'right' }}><strong>{summary ? pick(summary.v1) : '—'}</strong></td>
              <td style={{ textAlign: 'right' }}><strong>{summary ? pick(summary.v2) : '—'}</strong></td>
            </tr>
          ))}
        </tbody>
      </table>
      <Row label="Verdict agreement">{summary ? pct(summary.agreement) : '—'}</Row>
      <div style={{ display: 'flex', gap: '0.5rem', marginTop: '0.6rem' }}>
        <button onClick={() => onPromote(2)} disabled={!v2Available}
          style={{ ...btnStyle, background: '#22c55e', color: 'white', border: 'none' }}>
          Promote v2
        </button>
        <button onClick={() => onPromote(1)} style={btnStyle}>Rollback to v1</button>
      </div>
      <div style={{ fontSize: '0.7rem', color: '#9ca3af', marginTop: '0.5rem' }}>
        in-app A/B is the smoke test — gate real promotion on a fixed test set (mAP)
      </div>
    </Card>
  );
}

function DeployCard({ edge, config, models, modelId, setModelId, onPreload, onToggleFallback }) {
  return (
    <Card title="DEPLOYMENT">
      <Row label="Config version">v{config?.config_version ?? '—'}</Row>
      <Row label="Active workflow">{config?.workflow_id || 'server default'}</Row>
      <div style={{ marginTop: '0.4rem', fontSize: '0.75rem', color: '#6b7280' }}>
        Models on the edge box ({models.length})
      </div>
      {models.map((m) => (
        <div key={m.model_id} style={{ fontSize: '0.8rem', color: '#111827', padding: '1px 0' }}>
          {m.model_id} <span style={{ color: '#9ca3af' }}>({m.task_type})</span>
        </div>
      ))}
      <Row label="Cloud fallback">
        <button onClick={onToggleFallback} style={btnStyle}
          title="Edge box unreachable → retry the frame on the serverless cloud host">
          {config?.fallback_to_cloud ? 'ON — disable' : 'OFF — enable'}
        </button>
      </Row>
      <div style={{ marginTop: '0.6rem' }}>
        <div style={{ fontSize: '0.75rem', color: '#6b7280', marginBottom: '4px' }}>
          Pre-warm a model on the edge box (model/add) before promoting it
        </div>
        <div style={{ display: 'flex', gap: '0.4rem' }}>
          <input value={modelId} onChange={(e) => setModelId(e.target.value)}
            placeholder="dataset/version e.g. hard-hats/3"
            style={{ flex: 1, fontSize: '0.8rem', padding: '5px 8px', border: '1px solid #d1d5db', borderRadius: '6px' }} />
          <button onClick={onPreload} disabled={edge?.status !== 'up'} style={btnStyle}>Preload</button>
        </div>
      </div>
      <div style={{ fontSize: '0.7rem', color: '#9ca3af', marginTop: '0.5rem' }}>
        container/OS updates go through an orchestrator (Mender/Balena), not this panel
      </div>
    </Card>
  );
}

function Card({ title, children }) {
  return (
    <div style={{ border: '1px solid #e5e7eb', borderRadius: '8px', padding: '1rem', width: '340px', background: 'white' }}>
      <h3 style={{ margin: '0 0 0.75rem', fontSize: '0.9rem', color: '#6b7280' }}>{title}</h3>
      {children}
    </div>
  );
}

function Row({ label, children }) {
  return (
    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: '0.85rem', padding: '2px 0' }}>
      <span style={{ color: '#6b7280' }}>{label}</span>
      <strong style={{ color: '#111827' }}>{children}</strong>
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
