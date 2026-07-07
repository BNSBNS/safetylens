import { isNamedZone } from '@/lib/compliance';
import { SeverityBadge } from '@/components/SeverityBadge';

export function ComplianceStatus({ status, complianceSummary }) {
  const cs = complianceSummary;
  const hasSummary = cs && typeof cs.compliance_rate === 'number';

  const view = status === 'violation'
    ? { label: '🚨 VIOLATION — No hard hat',      color: 'white',   bg: '#ef4444' }
    : status === 'compliant'
    ? { label: '✅ COMPLIANT',                     color: 'white',   bg: '#22c55e' }
    : { label: 'NO PERSON DETECTED',              color: '#6b7280', bg: '#f3f4f6' };

  const zoneName = isNamedZone(cs?.zone_name) ? cs.zone_name : null;

  return (
    <div style={{
      backgroundColor: view.bg,
      color:           view.color,
      padding:         '1rem 2rem',
      borderRadius:    '8px',
      fontSize:        '1.25rem',
      fontWeight:      'bold',
      textAlign:       'center',
      minWidth:        '320px',
    }}>
      {zoneName && (
        <div style={{ fontSize: '0.7rem', fontWeight: 'normal', opacity: 0.8, marginBottom: '0.2rem', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
          {zoneName}
        </div>
      )}
      {view.label}
      {hasSummary && (
        <div style={{ fontSize: '0.8rem', fontWeight: 'normal', marginTop: '0.35rem', opacity: 0.92 }}>
          {cs.total_persons} person{cs.total_persons !== 1 ? 's' : ''} detected
          {' · '}
          {Math.round(cs.compliance_rate * 100)}% compliant
          {cs.meets_target === false && (
            <span style={{
              marginLeft: '0.5rem',
              padding: '2px 8px',
              borderRadius: '4px',
              fontSize: '0.65rem',
              fontWeight: 'bold',
              background: 'rgba(245, 158, 11, 0.9)',
              color: 'white',
            }}>
              BELOW SLA
            </span>
          )}
          <SeverityBadge severity={cs.severity} style={{ marginLeft: '0.5rem' }} />
        </div>
      )}
    </div>
  );
}
