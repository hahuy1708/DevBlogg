export type PostStatus = 'DRAFT' | 'PENDING' | 'IN_REVIEW' | 'PUBLISHED' | 'REJECTED';
export type Article = {
  id: string;
  slug: string;
  title: string;
  summary: string | null;
  author: string;
  tags: string[];
  published_at: string | null;
  updated_at: string;
};
export type Detail = Article & { content: string };
export type WorkspacePost = Detail & {
  status: PostStatus;
  version: number;
  author_id: string;
  assigned_moderator_id: string | null;
  reviewer: string | null;
  review_expired: boolean;
  rejection_reason: string;
};
export type PostInput = Pick<Detail, 'title' | 'summary' | 'content' | 'tags'>;
export type ReviewAction = 'claim' | 'approve' | 'reject' | 'release';
export type Page<T> = {
  count: number;
  results: T[];
  next: string | null;
  previous: string | null;
};
