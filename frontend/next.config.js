/** @type {import('next').NextConfig} */

// Proxy /api/* to the FastAPI backend so the browser stays same-origin: no CORS,
// and the HttpOnly session cookie just works. In production, a reverse proxy
// (nginx/Caddy) routes /api → FastAPI and everything else → Next.
const BACKEND_ORIGIN = process.env.BACKEND_ORIGIN || 'http://localhost:8000';

const nextConfig = {
  async rewrites() {
    return [{ source: '/api/:path*', destination: `${BACKEND_ORIGIN}/api/:path*` }];
  },
};

module.exports = nextConfig;
