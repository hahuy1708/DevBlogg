'use client';

import { createContext, useContext, type ReactNode } from 'react';
import Link from 'next/link';
import { SquarePen } from 'lucide-react';
import { useProfile } from '@/hooks/useProfile';

const Context = createContext<ReturnType<typeof useProfile> | null>(null);

export function useAccount() {
  const account = useContext(Context);
  if (!account) throw new Error('Missing Account provider');
  return account;
}

export function Account({ children }: { children: ReactNode }) {
  const account = useProfile();
  const { profile } = account;
  return (
    <Context.Provider value={account}>
      <header className="masthead">
        <Link href="/" className="brand"><span aria-hidden="true">/</span> DevBlogg</Link>
        <nav className="site-nav" aria-label="Main">
          {profile ? <>
            <Link href="/my-posts">My posts</Link>
            {profile.role !== 'USER' && <Link href="/moderation">Review</Link>}
            <Link className="action" href="/write"><SquarePen size={16} />Write</Link>
            <Link className="avatar" href="/account" aria-label="Account">{profile.avatar_initials}</Link>
          </> : profile === null && <>
            <Link href="/login">Sign in</Link>
            <Link className="action" href="/register">Join DevBlogg</Link>
          </>}
        </nav>
      </header>
      <main>{children}</main>
    </Context.Provider>
  );
}

export function Protected({ children, reviewer = false }: { children: ReactNode; reviewer?: boolean }) {
  const { profile, error } = useAccount();
  if (profile === undefined) return <p role="status">Checking account…</p>;
  if (!profile) return <section className="panel">
    <h1>Sign in to continue</h1>
    {error && <p role="alert">{error}</p>}
    <Link href="/login">Sign in</Link>
  </section>;
  if (reviewer && profile.role === 'USER') return <p role="alert">Reviewer access required.</p>;
  return children;
}
