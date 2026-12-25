import Link from 'next/link';
import { notFound } from 'next/navigation';
import { ArrowLeft } from 'lucide-react';
import { article } from '@/services/publicPosts';
import { Byline, Tags } from '@/components/posts/Byline';
import Markdown from '@/components/posts/Markdown';
import DeleteArticle from '@/components/posts/DeleteArticle';

export default async function ArticlePage({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const post = await article(slug).catch(() => undefined);
  if (post === null) notFound();
  if (!post) return <p role="alert">Article unavailable. <Link href="/">Back to feed</Link></p>;
  return <article className="paper">
    <Link href="/" className="back"><ArrowLeft size={16} />All posts</Link>
    <h1>{post.title}</h1>
    <Byline post={post} />
    <Tags tags={post.tags} />
    <Markdown content={post.content} />
    <DeleteArticle post={post} />
  </article>;
}
