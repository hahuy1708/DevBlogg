'use client';

import Link from 'next/link';
import { Bold, CodeXml, Heading2, Italic, Link2, List, Quote } from 'lucide-react';
import { useAccount, Protected } from '@/components/Account';
import { usePostEditor } from '@/hooks/usePostEditor';
import Markdown from './Markdown';

const tools = [
  ['Heading', Heading2, '## ', '', 'Heading'],
  ['Bold', Bold, '**', '**', 'bold text'],
  ['Italic', Italic, '*', '*', 'italic text'],
  ['Link', Link2, '[', '](https://)', 'link text'],
  ['Code block', CodeXml, '\n```\n', '\n```\n', 'code'],
  ['Quote', Quote, '> ', '', 'quote'],
  ['List', List, '- ', '', 'item'],
] as const;

function Composer({ id }: { id?: string }) {
  const { profile } = useAccount();
  const { form, recovered, conflict, post, content, setContent, preview, setPreview, dirty, remember, busy, error,
    saved, area, insert, save, submit } = usePostEditor(id);
  if (id && !post) return error ? <p role="alert">{error} <Link href="/my-posts">My posts</Link></p>
    : <p role="status">Opening editor…</p>;
  if (!conflict && (post?.status === 'IN_REVIEW' || post?.status === 'PENDING')) {
    return <p>Editing is paused during review. <Link href="/my-posts">My posts</Link></p>;
  }
  const published = post?.status === 'PUBLISHED';
  const rejected = post?.status === 'REJECTED';
  const label = published ? 'Update live article' : rejected ? 'Save & resubmit' : 'Save draft';
  const wordCount = content.trim() ? content.trim().split(/\s+/).length : 0;
  return <section className="publication editor">
    <div className="heading-row">
      <h1>{post ? 'Edit article' : 'New article'}</h1>
      <Link href="/my-posts">My posts</Link>
    </div>
    {rejected && <p className="feedback">Reviewer feedback · {post.rejection_reason}</p>}
    {recovered && !saved && <p role="status">Restored unsaved changes from this tab.</p>}
    <form ref={form} method="post" onSubmit={save} onChange={() => remember()}>
      <fieldset disabled={busy}>
        <label>Title<input name="title" required maxLength={200} defaultValue={recovered?.title ?? post?.title}
          placeholder="What did you learn?" /></label>
        <label>Summary<input name="summary" maxLength={500} defaultValue={recovered?.summary ?? post?.summary ?? ''}
          placeholder="A short introduction for the feed" /></label>
        <label>Tags<input name="tags" defaultValue={recovered?.tags ?? post?.tags.join(', ')}
          placeholder="django, python, web · up to 8 tags" /></label>
        <div className="toolbar">
          <button type="button" aria-pressed={!preview} onClick={() => setPreview(false)}>Write</button>
          <button type="button" aria-pressed={preview} onClick={() => setPreview(true)}>Preview</button>
          {!preview && tools.map(([name, Icon, before, after, fallback]) =>
            <button type="button" key={name} title={name} aria-label={name}
              onClick={() => insert(before, after, fallback)}><Icon size={17} /></button>)}
        </div>
        {preview ? <div className="preview"><Markdown content={content || '*Nothing to preview yet.*'} /></div>
          : <textarea ref={area} className="source" aria-label="Article Markdown" rows={15}
              placeholder="Write your article in Markdown…" value={content}
              onChange={event => setContent(event.target.value)} />}
        <div className="actions">
          <span className="meta">{wordCount} words · {dirty ? 'Unsaved' : saved ? 'Saved' : post?.status ?? 'Markdown'}</span>
          <button type="submit" disabled={conflict || (!!post && !dirty)}>{busy ? 'Saving…' : label}</button>
          {post?.status === 'DRAFT' && <button type="button" className="action"
            disabled={dirty || !content.trim()} onClick={submit}>
            {profile?.role === 'USER' ? 'Submit for review' : 'Publish now'}
          </button>}
          {published && <Link href={'/posts/' + post.slug}>Read article</Link>}
        </div>
        {error && <p role="alert">{error}</p>}
      </fieldset>
    </form>
  </section>;
}

export default function Editor({ id }: { id?: string }) {
  return <Protected><Composer key={id ?? 'new'} id={id} /></Protected>;
}
