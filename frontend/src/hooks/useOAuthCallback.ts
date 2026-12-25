import { useEffect, useRef, useState } from 'react';
import { useRouter } from 'next/navigation';
import { authError, completeOAuth } from '@/services/authService';

export function useOAuthCallback() {
  const router = useRouter();
  const [error, setError] = useState('');
  const started = useRef(false);
  useEffect(() => {
    if (started.current) return;
    started.current = true;
    const params = new URLSearchParams(window.location.search);
    window.history.replaceState(null, '', '/auth/callback');
    completeOAuth(params.get('code'), params.get('state'))
      .then((notice) => {
        if (notice) setError(notice);
        else router.replace('/');
      })
      .catch((error) => setError(authError(error)));
  }, [router]);
  return error;
}
