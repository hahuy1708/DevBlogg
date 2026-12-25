'use client';

import Link from 'next/link';
import { useState } from 'react';
import { ArrowRight, RefreshCw } from 'lucide-react';
import { Protected, useAccount } from '@/components/Account';
import { useWorkspace } from '@/hooks/useWorkspace';
import type { WorkspacePost } from '@/lib/types/post';
import Markdown from './Markdown';
import { Byline, Tags } from './Byline';

const statusText = { DRAFT: 'Draft', PENDING: 'Awaiting review', IN_REVIEW: 'In review',
  PUBLISHED: 'Published', REJECTED: 'Needs changes' };

function Review({ post, act, busy }: {
  post: WorkspacePost;
  act: ReturnType<typeof useWorkspace>['act'];
  busy: boolean;
}) {
  const { profile } = useAccount();
  if (post.author_id === profile?.pk) return <p>Another reviewer must handle your post.</p>;
  if (post.status === 'PENDING' || post.review_expired) {
    return <button className="action" disabled={busy} onClick={() => act(post, 'claim')}>
      {post.review_expired ? 'Reclaim expired review' : 'Claim review'}
    </button>;
  }
  if (post.assigned_moderator_id !== profile?.pk) return <p>Claimed by @{post.reviewer}</p>;
  return <div className="decision">
    <Markdown content={post.content} />
    <div className="actions">
      <button disabled={busy} className="action" onClick={() => act(post, 'approve')}>Approve & publish</button>
      <button disabled={busy} onClick={() => act(post, 'release')}>Release</button>
    </div>
    <details>
      <summary>Request changes</summary>
      <form method="post" onSubmit={e => {
        e.preventDefault();
        act(post, 'reject', String(new FormData(e.currentTarget).get('reason')));
      }}>
        <label>Reason for rejection<textarea required name="reason" maxLength={1000} /></label>
        <button className="danger" disabled={busy}>Reject and send feedback</button>
      </form>
    </details>
  </div>;
}

function Collection({ kind }: { kind: 'mine' | 'drafts' | 'queue' }) {
  const { data, page, reload, act, busy, notice, error } = useWorkspace(kind);
  const queue = kind === 'queue';
  return <>
    <div className="actions">
      <span>{data && data.count + (data.count === 1 ? ' article' : ' articles')}</span>
      <button disabled={busy} onClick={() => reload()}><RefreshCw size={15} />Refresh</button>
    </div>
    {error && <p role="alert">{error}</p>}
    {notice && <p role="status">{notice}</p>}
    {!data && !error && <p role="status">Loading posts…</p>}
    {data?.count === 0 && <div className="empty">
      <h3>{queue ? 'The review queue is clear' : 'No articles here yet'}</h3>
      {!queue && <Link href="/write">Write an article <ArrowRight size={16} /></Link>}
    </div>}
    {data?.results.map(post => {
      const locked = ['PENDING', 'IN_REVIEW'].includes(post.status);
      return <article className="story" key={post.id}>
        <span className={'badge ' + post.status}>{statusText[post.status]}</span>
        <h3>{post.title}</h3>
        <Byline post={post} />
        {post.summary && <p>{post.summary}</p>}
        <Tags tags={post.tags} />
        {!queue && post.rejection_reason && <p className="feedback">Feedback · {post.rejection_reason}</p>}
        {queue ? <Review post={post} act={act} busy={busy} /> : <>
          {locked && <details><summary>Read submitted version</summary><Markdown content={post.content} /></details>}
          <div className="actions">
            {!locked && <Link href={'/write/' + post.id}>{post.status === 'DRAFT' ? 'Continue writing' : 'Edit'}</Link>}
            {post.status === 'PUBLISHED' && <Link href={'/posts/' + post.slug}>Read article</Link>}
            <button className="danger" disabled={busy} onClick={() => act(post, 'delete')}>Delete</button>
          </div>
        </>}
      </article>;
    })}
    {data && (data.next || data.previous) && <nav className="pager">
      <button disabled={busy || !data.previous} onClick={() => reload(page - 1)}>Previous</button>
      <span>Page {page}</span>
      <button disabled={busy || !data.next} onClick={() => reload(page + 1)}>Next</button>
    </nav>}
  </>;
}

export default function Workspace({ queue = false }: { queue?: boolean }) {
  const [drafts, setDrafts] = useState(false);
  const kind = queue ? 'queue' : drafts ? 'drafts' : 'mine';
  return <Protected reviewer={queue}>
    <section className="publication desk">
      <div className="heading-row">
        <h1>{queue ? 'Review queue' : 'My posts'}</h1>
        {!queue && <Link className="action" href="/write">New article</Link>}
      </div>
      {queue ? <p>Claim an article to read and decide. Each review lasts 30 minutes.</p> :
        <div className="toolbar">
          <button aria-pressed={!drafts} onClick={() => setDrafts(false)}>All posts</button>
          <button aria-pressed={drafts} onClick={() => setDrafts(true)}>Drafts</button>
        </div>}
      <Collection key={kind} kind={kind} />
    </section>
  </Protected>;
}
