'use client';

import { useRouter } from 'next/navigation';
import { useState } from 'react';
import { removePost } from '@/services/postService';
import { authError } from '@/services/authService';
import { useAccount } from '@/components/Account';
import type { Article } from '@/lib/types/post';

export default function DeleteArticle({ post }: { post: Article }) {
  const { profile } = useAccount();
  const router = useRouter();
  const [error, setError] = useState('');
  if (!profile || profile.role === 'USER') return null;
  async function remove() {
    if (!window.confirm('Remove “' + post.title + '” from publication?')) return;
    try {
      await removePost(post.id);
      router.replace('/');
      router.refresh();
    } catch (e) { setError(authError(e)); }
  }
  return <footer>
    <button className="danger" onClick={remove}>Remove article</button>
    {error && <p role="alert">{error}</p>}
  </footer>;
}
