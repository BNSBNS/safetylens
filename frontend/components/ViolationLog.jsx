import { isNamedZone } from '@/lib/compliance';
import { SeverityBadge } from '@/components/SeverityBadge';

export function ViolationLog({ log }) {
  return (
    <div style={{
      border:       '1px solid #e5e7eb',
      borderRadius: '8px',
      padding:      '1rem',
      width:        '380px',
      maxHeight:    '300px',
      overflowY:    'auto',
      background:   'white',
    }}>
      <h3 style={{ margin: '0 0 0.75rem', fontSize: '0.9rem', color: '#6b7280' }}>
        COMPLIANCE LOG
      </h3>

      {log.length === 0 && (
        <p style={{ color: '#9ca3af', fontSize: '0.85rem' }}>
          Waiting for detections...
        </p>
      )}

      {log.map((entry) => (
        <div key={entry.id} style={{
          display:        'flex',
          justifyContent: 'space-between',
          alignItems:     'center',
          padding:        '4px 0',
          borderBottom:   '1px solid #f3f4f6',
          fontSize:       '0.82rem',
          fontFamily:     'monospace',
          gap:            '0.4rem',
        }}>
          <span>{entry.status === 'violation' ? '🚨' : '✅'}</span>
          <span style={{ color: '#6b7280' }}>{entry.time}</span>
          {isNamedZone(entry.zone) && (
            <span style={{ color: '#6b7280', fontSize: '0.7rem' }}>{entry.zone}</span>
          )}
          <span style={{ color: entry.status === 'violation' ? '#ef4444' : '#22c55e' }}>
            {entry.class}
          </span>
          <span style={{ color: '#9ca3af' }}>
            {Math.round(entry.confidence * 100)}%
          </span>
          <SeverityBadge severity={entry.severity} />
        </div>
      ))}
    </div>
  );
}
