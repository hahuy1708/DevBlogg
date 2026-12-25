import { useEffect, useRef, useState, type FormEvent } from 'react';
import { useRouter } from 'next/navigation';
import type { WorkspacePost } from '@/lib/types/post';
import { loadPost, savePost, submitPost } from '@/services/postService';
import { authError } from '@/services/authService';

export function usePostEditor(id?: string) {
  const router = useRouter();
  const [post, setPost] = useState<WorkspacePost>();
  const [content, setContent] = useState('');
  const [preview, setPreview] = useState(false);
  const [dirty, setDirty] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [saved, setSaved] = useState(false);
  const area = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    if (!id) return;
    let active = true;
    loadPost(id).then(data => {
      if (active) {
        setContent(data.content);
        setPost(data);
      }
    }).catch(e => { if (active) setError(authError(e)); });
    return () => { active = false; };
  }, [id]);

  useEffect(() => {
    if (!dirty) return;
    const warn = (event: BeforeUnloadEvent) => { event.preventDefault(); };
    // Next links change routes without firing beforeunload.
    function guardLink(event: MouseEvent) {
      if (event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      const link = event.target instanceof Element && event.target.closest('a[href]');
      if (!link || link.getAttribute('target') === '_blank') return;
      if (!window.confirm('Discard unsaved changes?')) {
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
  }, [dirty]);

  function insert(before: string, after: string, fallback: string) {
    const editor = area.current;
    if (!editor) return;
    const { selectionStart: start, selectionEnd: end } = editor;
    const selected = content.slice(start, end) || fallback;
    setContent(content.slice(0, start) + before + selected + after + content.slice(end));
    setDirty(true);
    requestAnimationFrame(() => {
      editor.focus();
      editor.setSelectionRange(start + before.length, start + before.length + selected.length);
    });
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    setError('');
    setBusy(true);
    try {
      const result = await savePost({
        title: String(data.get('title')).trim(),
        summary: String(data.get('summary')).trim(),
        tags: String(data.get('tags')).split(',').map(tag => tag.trim()).filter(Boolean),
        content,
      }, post);
      setDirty(false);
      setSaved(true);
      setPost(result);
      if (result.status === 'PENDING') router.replace('/my-posts');
      else if (!post) router.replace('/write/' + result.id);
    } catch (e) { setError(authError(e)); }
    finally { setBusy(false); }
  }

  async function submit() {
    if (!post || dirty) return;
    setBusy(true);
    setError('');
    try {
      const result = await submitPost(post);
      setPost(result);
      router.replace(result.status === 'PUBLISHED' ? '/posts/' + result.slug : '/my-posts');
      router.refresh();
    } catch (e) { setError(authError(e)); }
    finally { setBusy(false); }
  }

  return { post, content, setContent, preview, setPreview, dirty, setDirty, busy, error,
    saved, area, insert, save, submit };
}
