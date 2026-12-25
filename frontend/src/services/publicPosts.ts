import type { Article, Detail, Page } from '@/lib/types/post';

const endpoint = process.env.API_URL || process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

async function read<T>(path: string): Promise<T | null> {
  const response = await fetch(new URL('/api/posts/' + path, endpoint), {
    cache: 'no-store',
    signal: AbortSignal.timeout(8000),
  });
  if (response.status === 404) return null;
  if (!response.ok) throw new Error('Posts unavailable');
  return response.json();
}

export function feed(page: number, tag: string) {
  const params = new URLSearchParams({ page: String(page), tag });
  return read<Page<Article>>('?' + params);
}

export function article(slug: string) {
  if (!/^[a-z0-9_-]+$/.test(slug) || slug === 'me') return Promise.resolve(null);
  return read<Detail>(encodeURIComponent(slug) + '/');
}
