import axios from 'axios';
import api, { ensureSession, sessionPost, setAccess } from '@/lib/axios';
import type { Profile, ProfileChanges, Provider } from '@/lib/types/auth';

type Credentials = { access?: string; detail?: string; user: Profile };

async function signIn(path: string, body: object) {
  const result = await sessionPost<Credentials>(path, body);
  if (!result.access) return result.detail || 'Check your email to continue.';
  setAccess(result.access, result.user.pk);
}

export const login = (email: string, password: string) => signIn('login', { email, password });

export function register(email: string, username: string, password1: string, password2: string) {
  return signIn('register', { email, username, password1, password2 });
}

export async function startOAuth(provider: Provider) {
  const start = await sessionPost<{ url: string } | { continue_at: string }>(`oauth/${provider}/start`);
  if ('continue_at' in start) {
    window.location.replace(start.continue_at);
    return;
  }
  sessionStorage.setItem('oauth_provider', provider);
  window.location.assign(start.url);
}

export async function verifyEmail() {
  const key = new URLSearchParams(window.location.search).get('key');
  if (!key) throw new Error('Invalid verification link.');
  await sessionPost('registration/verify-email', { key });
  return 'Email verified. You can now sign in.';
}

export async function completeOAuth(code: string | null, state: string | null) {
  const provider = sessionStorage.getItem('oauth_provider');
  sessionStorage.removeItem('oauth_provider');
  if (!code || !state || (provider !== 'google' && provider !== 'github')) {
    throw new Error('Sign-in was cancelled or expired. Please try again.');
  }
  return signIn(provider, { code, state });
}

export async function requestReset(email: string) {
  await sessionPost('password/reset', { email });
  return 'If this account exists, check your inbox for a reset link.';
}

export async function resetPassword(new_password1: string, new_password2: string) {
  const params = new URLSearchParams(window.location.search);
  await sessionPost('password/reset/confirm', {
    uid: params.get('uid'), token: params.get('token'), new_password1, new_password2,
  });
  setAccess();
  return 'Password updated. Sign in with your new password.';
}

export async function currentUser() {
  await ensureSession();
  return (await api.get<Profile>('/api/auth/user/')).data;
}

export async function updateProfile(changes: ProfileChanges) {
  return (await api.patch<Profile>('/api/auth/user/', changes)).data;
}

export async function logout() {
  await sessionPost('logout');
  setAccess();
}

export async function banUser(userId: string, reason: string) {
  await api.post(`/api/moderation/users/${encodeURIComponent(userId.toLowerCase())}/ban/`, { reason });
}

export function authError(error: unknown): string {
  if (!axios.isAxiosError(error)) {
    return error instanceof Error ? error.message : 'Please try again.';
  }
  const data = error.response?.data;
  const details = data?.errors ?? data?.detail;
  if (typeof details === 'string') return details;
  if (details && typeof details === 'object') {
    return Object.values(details).flat().join(' ');
  }
  return error.response ? 'Unable to complete this request. Please try again.'
    : 'Could not reach DevBlogg. Check your connection and try again.';
}
