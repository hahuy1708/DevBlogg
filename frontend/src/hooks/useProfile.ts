import axios from 'axios';
import { useEffect, useState, type FormEvent } from 'react';
import type { Profile } from '@/lib/types/auth';
import * as auth from '@/services/authService';

export function useProfile() {
  const [profile, setProfile] = useState<Profile | null>();
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let active = true;
    auth.currentUser().then((user) => {
      if (active) setProfile(user);
    }).catch((error) => {
      if (!active) return;
      if (!axios.isAxiosError(error) || error.response?.status !== 401) {
        setError(auth.authError(error));
      }
      setProfile(null);
    });
    return () => { active = false; };
  }, []);

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setNotice('');
    setError('');
    try {
      await action();
    } catch (error) {
      if (axios.isAxiosError(error) && error.response?.status === 401) {
        setProfile(null);
        setError('Your session ended. Please sign in again.');
      } else setError(auth.authError(error));
    } finally {
      setBusy(false);
    }
  }

  function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    return run(async () => {
      const updated = await auth.updateProfile({
        display_name: String(data.get('display_name')).trim(),
        avatar_url: String(data.get('avatar_url')).trim() || null,
        bio: String(data.get('bio')).trim(),
      });
      setProfile(updated);
      setNotice('Profile saved.');
    });
  }

  function ban(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    const id = String(data.get('id')).trim();
    if (!window.confirm(`Ban account ${id}? Existing posts will stay visible.`)) return;
    return run(async () => {
      await auth.banUser(id, String(data.get('reason')));
      setNotice('Account banned.');
      form.reset();
    });
  }

  const logout = () => run(async () => {
    await auth.logout();
    setProfile(null);
  });

  return { profile, busy, notice, error, save, logout, ban };
}
