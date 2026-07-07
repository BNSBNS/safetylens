export function ModelStats({ stats, framesSampled = 0, v2Available, onSwitchVersion }) {
  const buttonLabel = !v2Available
    ? 'v2 not configured'
    : stats.activeVersion === 1
    ? 'Switch to v2 (retrained model)'
    : '✅ Running v2 — switch back to v1';

  return (
    <div style={{
      border:       '1px solid #e5e7eb',
      borderRadius: '8px',
      padding:      '1rem',
      width:        '340px',
      background:   'white',
    }}>
      <h3 style={{ margin: '0 0 0.75rem', fontSize: '0.9rem', color: '#6b7280' }}>
        SESSION + MODEL
      </h3>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '8px', marginBottom: '1rem' }}>
        {[
          ['Checks',       stats.totalChecks],
          ['Violations',   stats.violations],
          ['Compliance',   `${stats.complianceRate}%`],
          ['Active model', `v${stats.activeVersion}`],
        ].map(([label, value]) => (
          <div key={label} style={{
            background:   '#f9fafb',
            borderRadius: '6px',
            padding:      '8px',
            textAlign:    'center',
          }}>
            <div style={{ fontSize: '1.25rem', fontWeight: 'bold' }}>{value}</div>
            <div style={{ fontSize: '0.75rem', color: '#9ca3af' }}>{label}</div>
          </div>
        ))}
      </div>

      <div style={{ borderTop: '1px solid #f3f4f6', paddingTop: '0.75rem' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.85rem', marginBottom: '4px' }}>
          <span>v1 avg confidence</span>
          <strong style={{ color: '#6b7280' }}>
            {stats.avgConfV1 ? `${stats.avgConfV1}%` : '—'}
          </strong>
        </div>
        <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.85rem' }}>
          <span>v2 avg confidence</span>
          <strong style={{ color: '#22c55e' }}>
            {stats.avgConfV2 ? `${stats.avgConfV2}%` : '—'}
          </strong>
        </div>
      </div>

      <div style={{
        borderTop:      '1px solid #f3f4f6',
        marginTop:      '0.75rem',
        paddingTop:     '0.75rem',
        display:        'flex',
        justifyContent: 'space-between',
        alignItems:     'center',
        fontSize:       '0.85rem',
      }}>
        <span>📤 Frames sampled</span>
        <strong style={{ color: framesSampled ? '#22c55e' : '#9ca3af' }}>
          {framesSampled}
        </strong>
      </div>
      <div style={{ fontSize: '0.7rem', color: '#9ca3af', marginTop: '2px' }}>
        active learning → dataset annotation queue
      </div>

      <button
        onClick={onSwitchVersion}
        disabled={!v2Available}
        style={{
          width:        '100%',
          marginTop:    '0.75rem',
          padding:      '8px',
          borderRadius: '6px',
          border:       '1px solid #d1d5db',
          cursor:       v2Available ? 'pointer' : 'not-allowed',
          opacity:      v2Available ? 1 : 0.6,
          fontSize:     '0.85rem',
          background:   stats.activeVersion === 2 ? '#dcfce7' : 'white',
        }}
      >
        {buttonLabel}
      </button>
    </div>
  );
}
