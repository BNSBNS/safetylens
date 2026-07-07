'use client';
import { useEffect, useState } from 'react';

const HEALTH_INTERVAL_MS = 4000;
// Non-secret: only used by the health dot to ping the local server for reachability.
const LOCAL_URL = process.env.NEXT_PUBLIC_LOCAL_INFERENCE_URL || 'http://localhost:9001';

// Flip the live inference host between Roboflow's hosted API and a local Docker
// inference server — the same Workflow either way. The dot reflects whether the
// local Docker server is reachable; the strip below states which host is actively
// serving inference right now.
export function DeploymentToggle({ deploymentMode, onChange }) {
  const [localHealth, setLocalHealth] = useState('unknown'); // 'unknown' | 'up' | 'down'

  useEffect(() => {
    let cancelled = false;
    const ping = async () => {
      try {
        await fetch(`${LOCAL_URL}/`, { mode: 'no-cors' });
        if (!cancelled) setLocalHealth('up');
      } catch {
        if (!cancelled) setLocalHealth('down');
      }
    };
    ping();
    const interval = setInterval(ping, HEALTH_INTERVAL_MS);
    return () => { cancelled = true; clearInterval(interval); };
  }, []);

  const dotColor = localHealth === 'up' ? '#22c55e' : localHealth === 'down' ? '#ef4444' : '#9ca3af';

  const options = [
    { mode: 'cloud', label: '☁ Cloud (serverless)' },
    { mode: 'local', label: '🖥 Local (Docker :9001)' },
  ];
  const activeLabel = options.find((o) => o.mode === deploymentMode)?.label ?? '';

  return (
    <div style={{ border: '1px solid #e5e7eb', borderRadius: '8px', padding: '1rem', width: '340px', background: 'white' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.75rem' }}>
        <h3 style={{ margin: 0, fontSize: '0.9rem', color: '#6b7280' }}>DEPLOYMENT</h3>
        <span style={{ display: 'flex', alignItems: 'center', gap: '6px', fontSize: '0.7rem', color: '#9ca3af' }}>
          <span style={{ width: '8px', height: '8px', borderRadius: '50%', background: dotColor }} />
          local server: {localHealth}
        </span>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '8px' }}>
        {options.map(({ mode, label }) => {
          const active = deploymentMode === mode;
          return (
            <button
              key={mode}
              onClick={() => onChange(mode)}
              style={{
                padding:      '8px',
                borderRadius: '6px',
                border:       active ? '2px solid #22c55e' : '1px solid #d1d5db',
                background:   active ? '#dcfce7' : 'white',
                color:        active ? '#166534' : '#374151',
                fontSize:     '0.8rem',
                fontWeight:   active ? 'bold' : 'normal',
                cursor:       'pointer',
              }}
            >
              {label}
            </button>
          );
        })}
      </div>

      <div style={{
        marginTop:    '0.6rem',
        padding:      '6px 8px',
        borderRadius: '6px',
        background:   '#f0fdf4',
        border:       '1px solid #bbf7d0',
        fontSize:     '0.8rem',
        color:        '#166534',
        textAlign:    'center',
      }}>
        ▶ Inferring on: <strong>{activeLabel}</strong>
      </div>

      <p style={{ margin: '0.6rem 0 0', fontSize: '0.7rem', color: '#9ca3af', lineHeight: 1.4 }}>
        Same Workflow on both hosts — only the base URL differs. In Local mode <em>inference runs
        on-prem</em> on this host; the only thing sent to the cloud is the <em>new sampled images</em>
        for annotation (active learning). Fully offline sites would need a no-upload Workflow variant.
      </p>
    </div>
  );
}
