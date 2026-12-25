import Link from 'next/link';
import { ArrowRight, Layers, SquarePen } from 'lucide-react';
import { feed } from '@/services/publicPosts';
import { Byline, Tags } from '@/components/posts/Byline';

type Query = { page?: string; tag?: string };

export default async function Home({ searchParams }: { searchParams: Promise<Query> }) {
  const query = await searchParams;
  const tag = typeof query.tag === 'string' ? query.tag.trim() : '';
  const page = Math.max(1, Number.parseInt(query.page || '1', 10) || 1);
  const posts = await feed(page, tag).catch(() => undefined);
  const href = (n: number) => '/?' + new URLSearchParams({ tag, page: String(n) });
  return <section className="publication">
    <div className="cover">
      <div>
        <span className="kicker">Community journal</span>
        <h1>Developer notes</h1>
        <p>Practical guides, experiments and lessons from the people building software.</p>
      </div>
      <div className="cover-art" aria-hidden="true"><Layers strokeWidth={1.1} /><span>&lt;/&gt;</span></div>
    </div>
    <div className="heading-row">
      <h2>{tag ? '#' + tag : 'Latest posts'}</h2>
      {tag && <Link href="/">Clear filter</Link>}
    </div>
    {posts === undefined ? <p role="alert">The feed is unavailable. <Link href="/">Try again</Link></p>
      : !posts?.results.length ? <div className="empty">
        <SquarePen size={28} />
        <h3>{tag || page > 1 ? 'No posts here' : 'No published posts yet'}</h3>
        {tag || page > 1 ? <Link href="/">See all posts</Link> :
          <Link href="/write">Write the first article <ArrowRight size={16} /></Link>}
      </div>
      : <>
        <div className="stories">
          {posts.results.map(post => <article key={post.id} className="story">
            <Byline post={post} />
            <h3><Link href={'/posts/' + post.slug}>{post.title}</Link></h3>
            {post.summary && <p>{post.summary}</p>}
            <Tags tags={post.tags} />
          </article>)}
        </div>
        <nav className="pager" aria-label="Feed pages">
          {posts.previous && <Link href={href(page - 1)}>Previous</Link>}
          <span>Page {page}</span>
          {posts.next && <Link href={href(page + 1)}>Next</Link>}
        </nav>
      </>}
  </section>;
}
