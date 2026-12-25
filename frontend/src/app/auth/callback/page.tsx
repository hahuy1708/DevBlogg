'use client';

import Link from 'next/link';
import { useOAuthCallback } from '@/hooks/useOAuthCallback';

export default function AuthCallback() {
  const error = useOAuthCallback();
  return (
    <section className="panel">
      <h1>{error ? 'Sign-in interrupted' : 'Signing you in…'}</h1>
      {error && <><p role="alert">{error}</p><Link href="/login">Back to sign in</Link></>}
    </section>
  );
}
