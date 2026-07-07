import { useEffect, useRef, useState } from 'react';
import { hasViolation } from '@/lib/compliance';

const FRAMES_TO_CONFIRM = 3;

// Smooths the per-frame compliance signal. The returned status ('none' |
// 'compliant' | 'violation') only changes after FRAMES_TO_CONFIRM consecutive
// frames agree, so a single noisy frame can't flip the banner red/green.
export function useStableStatus(predictions) {
  const [stable, setStable] = useState('none');
  const candidate = useRef({ value: 'none', count: 0 });

  useEffect(() => {
    const raw = predictions.length === 0
      ? 'none'
      : hasViolation(predictions) ? 'violation' : 'compliant';

    if (raw === candidate.current.value) {
      candidate.current.count += 1;
    } else {
      candidate.current = { value: raw, count: 1 };
    }

    if (candidate.current.count >= FRAMES_TO_CONFIRM) {
      setStable((prev) => (prev === raw ? prev : raw));
    }
  }, [predictions]);

  return stable;
}
