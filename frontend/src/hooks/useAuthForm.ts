import { useState, type FormEvent } from 'react';
import { useRouter } from 'next/navigation';
import type { AuthMode, Provider } from '@/lib/types/auth';
import * as auth from '@/services/authService';

export function useAuthForm(mode: AuthMode) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  async function run(action: () => Promise<string | void>) {
    setBusy(true);
    setNotice('');
    setError('');
    try {
      const message = await action();
      if (message) setNotice(message);
      else router.replace('/');
    } catch (error) {
      setError(auth.authError(error));
    } finally {
      setBusy(false);
    }
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const email = String(data.get('email') ?? '').trim();
    const password = String(data.get('password') ?? '');
    const confirm = String(data.get('confirm') ?? '');
    const username = String(data.get('username') ?? '').trim();
    return run(() => {
      switch (mode) {
        case 'login': return auth.login(email, password);
        case 'register': return auth.register(email, username, password, confirm);
        case 'forgot': return auth.requestReset(email);
        case 'reset': return auth.resetPassword(password, confirm);
        case 'verify': return auth.verifyEmail();
      }
    });
  }

  async function social(provider: Provider) {
    setBusy(true);
    setError('');
    try {
      await auth.startOAuth(provider);
    } catch (error) {
      setError(auth.authError(error));
      setBusy(false);
    }
  }

  return { submit, social, busy, error, notice };
}
