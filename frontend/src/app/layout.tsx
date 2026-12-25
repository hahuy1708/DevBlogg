// src/app/layout.tsx
import type { Metadata } from 'next';
import Link from 'next/link';
import './globals.css';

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
      <body>
        <header className="masthead">
          <Link href="/" className="brand"><span aria-hidden="true">/</span> DevBlogg</Link>
          <span className="tagline">Developer community</span>
        </header>
        <main>{children}</main>
      </body>
    </html>
  );
}
