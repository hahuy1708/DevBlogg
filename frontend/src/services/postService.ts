import api from '@/lib/axios';
import type { Page, PostInput, ReviewAction, WorkspacePost } from '@/lib/types/post';

export async function listPosts(kind: 'mine' | 'drafts' | 'queue', page: number) {
  const urls = { mine: '/api/posts/me/', drafts: '/api/posts/me/drafts/', queue: '/api/moderation/queue/' };
  return (await api.get<Page<WorkspacePost>>(urls[kind], { params: { page } })).data;
}

export async function loadPost(id: string) {
  return (await api.get<WorkspacePost>(`/api/posts/${encodeURIComponent(id)}/`)).data;
}

export async function savePost(input: PostInput, post: WorkspacePost) {
  return (await api.patch<WorkspacePost>(`/api/posts/${post.id}/`,
    { ...input, version: post.version }, { accountId: post.author_id })).data;
}

export async function createPost(input: PostInput, requestId: string, accountId: string) {
  const response = await api.post<WorkspacePost>('/api/posts/', { ...input, request_id: requestId }, { accountId });
  // A replay returns the original draft. Apply the latest text with its version.
  return response.status === 200 ? savePost(input, response.data) : response.data;
}

export async function removePost(id: string, version: number) {
  await api.delete(`/api/posts/${id}/`, { params: { version } });
}

export async function submitPost(post: WorkspacePost) {
  return (await api.post<WorkspacePost>(`/api/posts/${post.id}/publish/`,
    { version: post.version }, { accountId: post.author_id })).data;
}

export async function reviewPost(post: WorkspacePost, action: ReviewAction, reason?: string) {
  return (await api.post<WorkspacePost>(`/api/moderation/posts/${post.id}/${action}/`,
    { version: post.version, reason })).data;
}
