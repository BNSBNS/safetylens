const SEVERITY_STYLE = {
  medium:   { background: '#fef3c7', color: '#92400e' },
  high:     { background: '#fee2e2', color: '#991b1b' },
  critical: { background: '#991b1b', color: '#ffffff' },
};

export function SeverityBadge({ severity, style }) {
  if (!severity || severity === 'none') return null;
  return (
    <span style={{
      padding: '2px 6px',
      borderRadius: '3px',
      fontSize: '0.65rem',
      fontWeight: 'bold',
      textTransform: 'uppercase',
      ...(SEVERITY_STYLE[severity] || {}),
      ...style,
    }}>
      {severity}
    </span>
  );
}
