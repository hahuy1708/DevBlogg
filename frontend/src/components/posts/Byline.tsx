import Link from 'next/link';
import type { Article } from '@/lib/types/post';

export function Tags({ tags }: { tags: string[] }) {
  return tags.length > 0 && <div className="tags">
    {tags.map(tag => <Link key={tag} href={'/?tag=' + encodeURIComponent(tag)}>#{tag}</Link>)}
  </div>;
}

export function Byline({ post }: { post: Article }) {
  const date = post.published_at || post.updated_at;
  return <div className="byline">
    <span className="monogram">{post.author.slice(0, 2).toUpperCase()}</span>
    <strong>{post.author}</strong>
    <time dateTime={date}>{new Date(date).toLocaleDateString('en-US', {
      month: 'short', day: 'numeric', year: 'numeric', timeZone: 'UTC',
    })}</time>
  </div>;
}
