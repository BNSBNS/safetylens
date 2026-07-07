'use client';
import { useEffect, useRef, useState } from 'react';
import { VIOLATION_CLASS } from '@/lib/compliance';

export function VideoFeed({ videoRef, predictions, frameWidth, frameHeight }) {
  const canvasRef = useRef(null);
  const [cameraError, setCameraError] = useState(null);

  // Start webcam — fail LOUD (matches the inference error pattern) so a dead or
  // denied camera doesn't masquerade as "NO PERSON DETECTED".
  useEffect(() => {
    let stream;
    if (!navigator.mediaDevices?.getUserMedia) {
      setCameraError('Camera needs a secure context (https or localhost).');
      return;
    }
    navigator.mediaDevices
      .getUserMedia({ video: true })
      .then((s) => {
        stream = s;
        if (!videoRef.current) return;
        videoRef.current.srcObject = s;
        // Swallow the benign AbortError when the element reloads before play() resolves.
        videoRef.current.play().catch(() => {});
        setCameraError(null);
      })
      .catch((err) => {
        console.error('Webcam error:', err);
        setCameraError(
          err?.name === 'NotAllowedError'
            ? 'Camera permission denied — allow access and reload.'
            : 'No camera found or it could not be started.',
        );
      });

    return () => {
      stream?.getTracks().forEach((t) => t.stop());
    };
  }, [videoRef]);

  // Draw bounding boxes on canvas overlay
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || !predictions?.length) {
      canvasRef.current?.getContext('2d')
        .clearRect(0, 0, canvasRef.current.width, canvasRef.current.height);
      return;
    }

    canvas.width  = frameWidth;
    canvas.height = frameHeight;
    const ctx = canvas.getContext('2d');
    ctx.clearRect(0, 0, canvas.width, canvas.height);

    for (const pred of predictions) {
      const { x, y, width, height, class: cls, confidence } = pred;
      // The video is CSS-mirrored (selfie view) but this canvas is NOT — so we
      // mirror the box x-coordinate here, in pixel space, while label TEXT stays
      // upright.
      const x1 = frameWidth - (x + width / 2);
      const y1 = y - height / 2;

      const isViolation = cls === VIOLATION_CLASS;
      const color       = isViolation ? '#ef4444' : '#22c55e';

      ctx.strokeStyle = color;
      ctx.lineWidth   = 3;
      ctx.strokeRect(x1, y1, width, height);

      const label  = `${cls}  ${Math.round(confidence * 100)}%`;
      ctx.font     = 'bold 14px monospace';
      const textW  = ctx.measureText(label).width + 8;
      ctx.fillStyle = color;
      ctx.fillRect(x1, y1 - 22, textW, 22);

      ctx.fillStyle = 'white';
      ctx.fillText(label, x1 + 4, y1 - 6);
    }
  }, [predictions, frameWidth, frameHeight]);

  return (
    <div style={{ position: 'relative', display: 'inline-block' }}>
      <video
        ref={videoRef}
        style={{
          width:        '480px',
          transform:    'scaleX(-1)',
          display:      'block',
          borderRadius: '8px',
          background:   '#111827',
          minHeight:    '270px',
        }}
        playsInline
        muted
      />
      <canvas
        ref={canvasRef}
        style={{
          position:      'absolute',
          top:           0,
          left:          0,
          width:         '100%',
          height:        '100%',
          pointerEvents: 'none',
        }}
      />
      {cameraError && (
        <div style={{
          position:       'absolute',
          inset:          0,
          display:        'flex',
          alignItems:     'center',
          justifyContent: 'center',
          textAlign:      'center',
          padding:        '1rem',
          borderRadius:   '8px',
          background:     'rgba(17, 24, 39, 0.85)',
          color:          'white',
          fontSize:       '0.85rem',
        }}>
          📷 {cameraError}
        </div>
      )}
    </div>
  );
}
