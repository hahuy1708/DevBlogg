import { useEffect, useRef, useState, type FormEvent } from 'react';
import { useRouter } from 'next/navigation';
import type { PostInput, WorkspacePost } from '@/lib/types/post';
import { createPost, loadPost, savePost, submitPost } from '@/services/postService';
import { authError } from '@/services/authService';
import { useAccount } from '@/components/Account';

// A recovered /write form can save again before the first POST returns.
// Serialize its writes and keep the last successful ID/version across retries.
function createDraftSaver(writerId: string) {
  let requestId: string;
  let latest: Promise<WorkspacePost | undefined> = Promise.resolve(undefined);
  return (input: PostInput) => {
    requestId ??= Array.from(crypto.getRandomValues(new Uint8Array(16)), b => b.toString(16).padStart(2, '0')).join('');
    const previous = latest;
    const request = previous.then(post => post ? savePost(input, post) : createPost(input, requestId, writerId));
    latest = request.catch(() => previous);
    return request;
  };
}

type Draft = {
  title: string; summary: string; tags: string; content: string; version?: number;
  saveNew: ReturnType<typeof createDraftSaver>;
};

// Only used by the mounted client editor. Back/Forward can remove the form
// before popstate fires. Keep a tab-local copy without persisting private text.
const drafts = new Map<string, Draft>();

export function usePostEditor(id?: string) {
  const router = useRouter();
  const { profile } = useAccount();
  const key = 'devblogg.draft.' + profile?.pk + '.' + (id ?? 'new');
  const [recovered] = useState(() => drafts.get(key));
  const [saveNew] = useState(() => recovered?.saveNew ?? createDraftSaver(profile?.pk ?? ''));
  const form = useRef<HTMLFormElement>(null);
  const [post, setPost] = useState<WorkspacePost>();
  const [content, setContent] = useState(recovered?.content ?? '');
  const [preview, setPreview] = useState(false);
  const [dirty, setDirty] = useState(!!recovered);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [saved, setSaved] = useState(false);
  const area = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    if (!id) return;
    let active = true;
    loadPost(id).then(data => {
      if (active) {
        if (!recovered) setContent(data.content);
        else if (recovered.version !== data.version) {
          setError('There is a newer version. Copy your recovered writing before reloading.');
        }
        setPost(data);
      }
    }).catch(e => { if (active) setError(authError(e)); });
    return () => { active = false; };
  }, [id, recovered]);

  function remember(text = area.current?.value ?? content) {
    if (!form.current) return;
    const fields = form.current.elements;
    const value = (name: string) => (fields.namedItem(name) as HTMLInputElement).value;
    drafts.set(key, {
      title: value('title'), summary: value('summary'), tags: value('tags'), content: text,
      version: recovered && !saved ? recovered.version : post?.version, saveNew,
    });
    setDirty(true);
  }

  useEffect(() => {
    if (!dirty) return;
    const warn = (event: BeforeUnloadEvent) => { event.preventDefault(); };
    // Next links change routes without firing beforeunload.
    function guardLink(event: MouseEvent) {
      if (event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      const link = event.target instanceof Element && event.target.closest('a[href]');
      if (!link || link.getAttribute('target') === '_blank') return;
      if (window.confirm('Discard unsaved changes?')) {
        drafts.delete(key);
      } else {
        event.preventDefault();
        event.stopPropagation();
      }
    }
    window.addEventListener('beforeunload', warn);
    document.addEventListener('click', guardLink, true);
    return () => {
      window.removeEventListener('beforeunload', warn);
      document.removeEventListener('click', guardLink, true);
    };
  }, [dirty, key]);

  function insert(before: string, after: string, fallback: string) {
    const editor = area.current;
    if (!editor) return;
    const { selectionStart: start, selectionEnd: end } = editor;
    const selected = content.slice(start, end) || fallback;
    const text = content.slice(0, start) + before + selected + after + content.slice(end);
    setContent(text);
    remember(text);
    requestAnimationFrame(() => {
      editor.focus();
      editor.setSelectionRange(start + before.length, start + before.length + selected.length);
    });
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy || conflict) return;
    const source = event.currentTarget;
    const snapshot = drafts.get(key);
    const data = new FormData(source);
    setError('');
    setBusy(true);
    try {
      const input = {
        title: String(data.get('title')).trim(),
        summary: String(data.get('summary')).trim(),
        tags: String(data.get('tags')).split(',').map(tag => tag.trim()).filter(Boolean),
        content,
      };
      const result = await (post ? savePost(input, post) : saveNew(input));
      // Back and Forward may have opened another editor under the same key.
      if (drafts.get(key) === snapshot) drafts.delete(key);
      if (form.current !== source) return;
      setDirty(false);
      setSaved(true);
      setPost(result);
      if (result.status === 'PENDING') return router.replace('/my-posts');
      if (!post) return router.replace('/write/' + result.id);
    } catch (e) { setError(authError(e)); }
    setBusy(false);
  }

  async function submit() {
    const source = form.current;
    if (!source || !post || dirty || busy) return;
    setBusy(true);
    setError('');
    try {
      const result = await submitPost(post);
      if (form.current !== source) return;
      setPost(result);
      router.replace(result.status === 'PUBLISHED' ? '/posts/' + result.slug : '/my-posts');
      router.refresh();
    } catch (e) {
      setError(authError(e));
      setBusy(false);
    }
  }

  const conflict = !!recovered && recovered.version !== post?.version && !saved;
  return { form, recovered, conflict, post, content, setContent, preview, setPreview, dirty, remember, busy, error,
    saved, area, insert, save, submit };
}
