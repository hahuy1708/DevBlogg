'use client';

import Link from 'next/link';
import { useAccount } from '@/components/Account';

export default function AccountPage() {
  const { profile, busy, notice, error, save, ban, logout } = useAccount();
  if (profile === undefined) return <p role="status">Loading account…</p>;
  if (!profile) return (
    <section className="panel">
      <h1>Welcome to DevBlogg</h1>
      <p>Sign in to manage your developer profile.</p>
      {error && <p role="alert">{error}</p>}
      <Link className="primary" href="/login">Sign in</Link>
      <footer><Link href="/register">Create an account</Link></footer>
    </section>
  );

  return (
    <section className="panel">
      <div className="flex items-center gap-4">
        <div className="avatar" style={profile.avatar_url
          ? { backgroundImage: `url(${JSON.stringify(profile.avatar_url)})` } : undefined}>
          {!profile.avatar_url && profile.avatar_initials}
        </div>
        <div className="min-w-0 wrap-anywhere">
          <h1>{profile.display_name || profile.username}</h1>
          <p>{profile.email}</p>
        </div>
      </div>
      <p className="meta">@{profile.username} · {profile.role}</p>
      <form method="post" onSubmit={save}>
        <label>Display name<input name="display_name" maxLength={100} defaultValue={profile.display_name} /></label>
        <label>Avatar URL<input name="avatar_url" type="url" maxLength={1024} defaultValue={profile.avatar_url ?? ''} placeholder="https://" /></label>
        <label>Bio<textarea name="bio" rows={3} maxLength={500} defaultValue={profile.bio} /></label>
        {error && <p role="alert">{error}</p>}
        {notice && <p role="status">{notice}</p>}
        <div className="flex gap-3">
          <button className="primary" disabled={busy}>Save profile</button>
          <button type="button" disabled={busy} onClick={logout}>Sign out</button>
        </div>
      </form>
      {profile.role === 'ADMIN' && (
        <details className="mt-6">
          <summary>Account moderation</summary>
          <form method="post" onSubmit={ban} className="mt-4">
            <label>User ID
              <input name="id" required title="Enter a UUID in 8-4-4-4-12 format"
                pattern="[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}" />
            </label>
            <label>Reason<input name="reason" required maxLength={500} /></label>
            <button disabled={busy}>Ban account</button>
          </form>
        </details>
      )}
    </section>
  );
}
