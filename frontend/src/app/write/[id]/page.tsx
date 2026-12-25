import { notFound } from 'next/navigation';
import Editor from '@/components/posts/Editor';

export default async function Edit({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  if (!/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/.test(id)) notFound();
  return <Editor id={id} />;
}
