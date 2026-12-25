// src/app/layout.tsx
import type { Metadata } from 'next';
import './globals.css';
import './publishing.css';

export const metadata: Metadata = {
  title: 'DevBlogg',
  description: 'A place for developers to share what they learn.',
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
