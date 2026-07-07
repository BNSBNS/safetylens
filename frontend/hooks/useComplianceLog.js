import { useState, useCallback, useMemo, useRef } from 'react';
import { VIOLATION_CLASS } from '@/lib/compliance';

const MAX_CONF_SAMPLES = 200;

export function useComplianceLog() {
  const [log, setLog] = useState([]);
  const [statsV1, setStatsV1] = useState([]);
  const [statsV2, setStatsV2] = useState([]);
  const [activeVersion, setActiveVersion] = useState(1);
  const nextId = useRef(0);

  const addEntry = useCallback((predictions, complianceSummary) => {
    if (!predictions.length) return;

    const violating = predictions.find((p) => p.class === VIOLATION_CLASS);
    const subject = violating ?? predictions[0];

    const entry = {
      id:         nextId.current++,
      time:       new Date().toLocaleTimeString(),
      status:     violating ? 'violation' : 'compliant',
      class:      subject.class,
      confidence: subject.confidence,
      severity:   complianceSummary?.severity ?? null,
      zone:       complianceSummary?.zone_name ?? null,
    };

    setLog((prev) => [entry, ...prev].slice(0, 50));

    const push = (prev) => [...prev, subject.confidence].slice(-MAX_CONF_SAMPLES);
    if (activeVersion === 1) {
      setStatsV1(push);
    } else {
      setStatsV2(push);
    }
  }, [activeVersion]);

  const avg = (arr) =>
    arr.length ? ((arr.reduce((a, b) => a + b, 0) / arr.length) * 100).toFixed(1) : null;

  const stats = useMemo(() => ({
    totalChecks:    log.length,
    violations:     log.filter((e) => e.status === 'violation').length,
    complianceRate: log.length
      ? ((log.filter((e) => e.status === 'compliant').length / log.length) * 100).toFixed(1)
      : '100',
    avgConfV1: avg(statsV1),
    avgConfV2: avg(statsV2),
    activeVersion,
  }), [log, statsV1, statsV2, activeVersion]);

  return { log, stats, addEntry, setActiveVersion };
}
