import { isNamedZone } from '@/lib/compliance';

let audioCtx;

const SEVERITY_PROFILES = {
  medium:   { tones: [[660, 0.15]],                          gain: 0.2  },
  high:     { tones: [[880, 0.15], [660, 0.15]],             gain: 0.25 },
  critical: { tones: [[880, 0.1], [880, 0.1], [1100, 0.15]], gain: 0.3  },
};

export function playAlert(severity = 'medium', zoneName) {
  try {
    const Ctx = window.AudioContext || window.webkitAudioContext;
    if (Ctx) {
      audioCtx = audioCtx || new Ctx();
      if (audioCtx.state === 'suspended') audioCtx.resume();

      const profile = SEVERITY_PROFILES[severity] || SEVERITY_PROFILES.medium;
      let t = audioCtx.currentTime;

      for (const [freq, dur] of profile.tones) {
        const osc = audioCtx.createOscillator();
        const gain = audioCtx.createGain();
        osc.type = 'square';
        osc.frequency.setValueAtTime(freq, t);
        gain.gain.setValueAtTime(0.0001, t);
        gain.gain.exponentialRampToValueAtTime(profile.gain, t + 0.02);
        gain.gain.exponentialRampToValueAtTime(0.0001, t + dur);
        osc.connect(gain).connect(audioCtx.destination);
        osc.start(t);
        osc.stop(t + dur);
        t += dur + 0.05;
      }
    }
  } catch { /* audio is best-effort */ }

  try {
    if ('Notification' in window && Notification.permission === 'granted') {
      const zone = isNamedZone(zoneName) ? ` in ${zoneName}` : '';
      const level = severity !== 'medium' ? ` [${severity.toUpperCase()}]` : '';
      new Notification(`⚠️ PPE violation${zone}`, {
        body: `No hard hat detected${zone}.${level}`,
      });
    }
  } catch { /* notifications are best-effort */ }
}

export function requestAlertPermission() {
  try {
    if ('Notification' in window && Notification.permission === 'default') {
      Notification.requestPermission();
    }
  } catch { /* ignore */ }
}
