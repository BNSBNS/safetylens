import { NextResponse } from 'next/server';

// Cheap page-level gate: redirect to /login when the session cookie is absent.
// Real verification (signature/expiry) happens at the backend on every /api call;
// an expired-but-present cookie is caught there and the client bounces to /login.
const COOKIE = 'safetylens_session';

export function middleware(request) {
  const { pathname } = request.nextUrl;
  const hasSession = request.cookies.has(COOKIE);

  if (pathname.startsWith('/login')) {
    if (hasSession) return NextResponse.redirect(new URL('/', request.url));
    return NextResponse.next();
  }

  if (!hasSession) {
    return NextResponse.redirect(new URL('/login', request.url));
  }
  return NextResponse.next();
}

export const config = {
  // Everything except Next internals, static assets, and the proxied /api routes.
  matcher: ['/((?!_next/static|_next/image|favicon.ico|api).*)'],
};
