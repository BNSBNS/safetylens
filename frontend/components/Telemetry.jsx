// Live observability panel: the metrics you'd ship to Prometheus/Grafana in
// production, surfaced in-app so the monitoring story is concrete during a demo.
export function Telemetry({ deploymentMode, metrics = {}, servedBy }) {
  const { requests = 0, errors = 0, lastLatencyMs, avgLatencyMs, fps = 0 } = metrics;
  const hasErrors = errors > 0;
  const degraded = servedBy === 'cloud-fallback';

  const rows = [
    ['Host',           deploymentMode === 'local' ? 'Local (Docker)' : 'Cloud (serverless)'],
    ['Served by',      degraded ? 'cloud-fallback (degraded)' : servedBy || '—'],
    ['Throughput',     `${fps || 0} fps`],
    ['Latency (last)', lastLatencyMs != null ? `${lastLatencyMs} ms` : '—'],
    ['Latency (avg)',  avgLatencyMs != null ? `${avgLatencyMs} ms` : '—'],
    ['Requests',       requests],
    ['Errors',         errors],
  ];

  return (
    <div style={{
      border:       '1px solid #e5e7eb',
      borderRadius: '8px',
      padding:      '1rem',
      width:        '340px',
      background:   'white',
    }}>
      <h3 style={{ margin: '0 0 0.75rem', fontSize: '0.9rem', color: '#6b7280' }}>
        OBSERVABILITY
      </h3>
      <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
        {rows.map(([label, value]) => (
          <div key={label} style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.85rem' }}>
            <span style={{ color: '#6b7280' }}>{label}</span>
            <strong style={{ color: label === 'Errors' && hasErrors ? '#ef4444' : '#111827' }}>
              {value}
            </strong>
          </div>
        ))}
      </div>
      <div style={{ fontSize: '0.7rem', color: '#9ca3af', marginTop: '0.5rem' }}>
        latency measured server-side at the backend
      </div>
    </div>
  );
}
