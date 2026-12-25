import axios from 'axios';
import { useEffect, useState } from 'react';
import { authError } from '@/services/authService';
import { listPosts, removePost, reviewPost } from '@/services/postService';
import type { Page, ReviewAction, WorkspacePost } from '@/lib/types/post';

export function useWorkspace(kind: 'mine' | 'drafts' | 'queue') {
  const [data, setData] = useState<Page<WorkspacePost>>();
  const [page, setPage] = useState(1);
  const [revision, setRevision] = useState(0);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState('');

  useEffect(() => {
    let active = true;
    listPosts(kind, page).then(value => {
      if (active) setData(value);
    }).catch(e => {
      if (!active) return;
      if (page > 1 && axios.isAxiosError(e) && e.response?.status === 404) {
        setPage(1);
      } else setError(authError(e));
    });
    return () => { active = false; };
  }, [kind, page, revision]);

  function reload(number = page) {
    setData(undefined);
    setPage(number);
    setRevision(value => value + 1);
    setError('');
  }

  async function act(post: WorkspacePost, action: ReviewAction | 'delete', reason?: string) {
    if (action === 'delete' && !window.confirm('Delete “' + post.title + '”?')) return;
    setBusy(true);
    setError('');
    setNotice('');
    try {
      if (action === 'delete') await removePost(post.id, post.version);
      else await reviewPost(post, action, reason);
      const messages = { delete: 'Article deleted.', approve: 'Article published.',
        claim: 'Review claimed.', release: 'Returned to the queue.', reject: 'Feedback sent to the author.' };
      setNotice(messages[action]);
      const removed = ['approve', 'delete', 'reject'].includes(action);
      reload(removed && data?.results.length === 1 && page > 1 ? page - 1 : page);
    } catch (e) { setError(authError(e)); }
    finally { setBusy(false); }
  }

  return { data, page, reload, act, busy, notice, error };
}
