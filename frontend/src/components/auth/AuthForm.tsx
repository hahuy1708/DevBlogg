'use client';

import Link from 'next/link';
import type { AuthMode } from '@/lib/types/auth';
import { useAuthForm } from '@/hooks/useAuthForm';

const copy = {
  login: ['Welcome back', 'Sign in to your DevBlogg account.', 'Sign in'],
  register: ['Create an account', 'Set up your developer profile.', 'Create account'],
  forgot: ['Forgot password?', 'Enter your email to receive a reset link.', 'Send reset link'],
  reset: ['Reset password', 'Choose a new password for your account.', 'Save password'],
  verify: ['Verify email', 'Confirm this email address to complete registration.', 'Verify email'],
};

export default function AuthForm({ mode }: { mode: AuthMode }) {
  const { submit, social, busy, error, notice } = useAuthForm(mode);
  const [title, description, action] = copy[mode];
  const showSocial = mode === 'login' || mode === 'register';
  const newPassword = mode === 'register' || mode === 'reset';
  return (
    <section className="panel">
      <h1>{title}</h1>
      <p>{description}</p>
      {showSocial && (
        <>
          <div className="flex gap-3">
            <button disabled={busy} onClick={() => social('google')}>Google</button>
            <button disabled={busy} onClick={() => social('github')}>GitHub</button>
          </div>
          <div className="separator">or use email</div>
        </>
      )}
      <form method="post" onSubmit={submit}>
        {mode === 'register' && <label>Username<input name="username" required autoComplete="username" maxLength={150} /></label>}
        {(showSocial || mode === 'forgot') && <label>Email<input name="email" required type="email" autoComplete="email" /></label>}
        {(showSocial || newPassword) && <label>Password
          <input name="password" required type="password" autoComplete={newPassword ? 'new-password' : 'current-password'} />
        </label>}
        {newPassword && <label>Confirm password<input name="confirm" type="password" required autoComplete="new-password" /></label>}
        {mode === 'login' && <Link className="self-end" href="/forgot-password">Forgot password?</Link>}
        {error && <p role="alert">{error}</p>}
        {notice && <p role="status">{notice}</p>}
        <button className="primary" disabled={busy}>{busy ? 'Please wait…' : action}</button>
      </form>
      <footer>
        {mode === 'login'
          ? <>New here? <Link href="/register">Create an account</Link></>
          : <Link href="/login">Back to sign in</Link>}
      </footer>
    </section>
  );
}
