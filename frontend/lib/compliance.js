// The single source of truth for "what counts as a violation".
//
// Binary model: `hat` (any head covering = compliant) vs `no-hat` (bare head =
// violation). Change VIOLATION_CLASS here if your model's class names differ.
export const VIOLATION_CLASS = 'no-hat';

// True if any detection in the frame is a violation. Used by both the live
// status banner and the compliance log so they can never disagree.
export const hasViolation = (predictions) =>
  predictions.some((p) => p.class === VIOLATION_CLASS);

export const isNamedZone = (zone) => Boolean(zone && zone !== 'default');
