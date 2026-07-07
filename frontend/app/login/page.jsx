'use client';
import { useState } from 'react';
import { useRouter } from 'next/navigation';

export default function LoginPage() {
  const router = useRouter();
  const [mode, setMode]         = useState('login'); // 'login' | 'register'
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError]       = useState(null);
  const [busy, setBusy]         = useState(false);

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const res = await fetch(`/api/auth/${mode}`, {
        method:  'POST',
        headers: { 'Content-Type': 'application/json' },
        body:    JSON.stringify({ username, password }),
      });
      if (!res.ok) {
        const j = await res.json().catch(() => ({}));
        throw new Error(j.detail || `Request failed (HTTP ${res.status})`);
      }
      router.replace('/');
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div style={{
      minHeight:      '100vh',
      display:        'flex',
      alignItems:     'center',
      justifyContent: 'center',
      padding:        '1rem',
    }}>
      <form
        onSubmit={submit}
        style={{
          width:        '100%',
          maxWidth:     '360px',
          background:   'white',
          border:       '1px solid #e5e7eb',
          borderRadius: '12px',
          padding:      '1.5rem',
          boxShadow:    '0 1px 3px rgba(0,0,0,0.06)',
        }}
      >
        <h1 style={{ margin: '0 0 0.25rem', fontSize: '1.35rem' }}>SafetyLens</h1>
        <p style={{ margin: '0 0 1.25rem', color: '#6b7280', fontSize: '0.85rem' }}>
          {mode === 'login' ? 'Sign in to continue' : 'Create an account'}
        </p>

        <label style={{ display: 'block', fontSize: '0.8rem', color: '#374151', marginBottom: '0.75rem' }}>
          Username
          <input
            type="text"
            required
            minLength={3}
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            autoComplete="username"
            style={inputStyle}
          />
        </label>

        <label style={{ display: 'block', fontSize: '0.8rem', color: '#374151', marginBottom: '1rem' }}>
          Password
          <input
            type="password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
            style={inputStyle}
          />
        </label>

        {error && (
          <div style={{
            background:   '#fef2f2',
            border:       '1px solid #ef4444',
            color:        '#991b1b',
            borderRadius: '6px',
            padding:      '0.5rem 0.75rem',
            fontSize:     '0.8rem',
            marginBottom: '1rem',
          }}>
            {error}
          </div>
        )}

        <button
          type="submit"
          disabled={busy}
          style={{
            width:        '100%',
            padding:      '10px',
            borderRadius: '8px',
            border:       'none',
            background:   '#22c55e',
            color:        'white',
            fontWeight:   'bold',
            fontSize:     '0.9rem',
            cursor:       busy ? 'wait' : 'pointer',
            opacity:      busy ? 0.7 : 1,
          }}
        >
          {busy ? 'Please wait…' : mode === 'login' ? 'Sign in' : 'Create account'}
        </button>

        <p style={{ margin: '1rem 0 0', fontSize: '0.8rem', color: '#6b7280', textAlign: 'center' }}>
          {mode === 'login' ? "No account yet? " : 'Already have an account? '}
          <button
            type="button"
            onClick={() => { setMode(mode === 'login' ? 'register' : 'login'); setError(null); }}
            style={{ background: 'none', border: 'none', color: '#16a34a', cursor: 'pointer', padding: 0, font: 'inherit' }}
          >
            {mode === 'login' ? 'Register' : 'Sign in'}
          </button>
        </p>
      </form>
    </div>
  );
}

const inputStyle = {
  width:        '100%',
  marginTop:    '0.3rem',
  padding:      '8px 10px',
  borderRadius: '6px',
  border:       '1px solid #d1d5db',
  fontSize:     '0.9rem',
};
