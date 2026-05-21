import type { Metadata } from 'next';
import { Inter } from 'next/font/google';
import './globals.css';
import ClientLayout from './ClientLayout';

const inter = Inter({
  variable: '--font-inter',
  subsets: ['latin'],
  display: 'swap',
});

export const metadata: Metadata = {
  title: 'The UAP Archive - Declassified UAP/UFO Document Portal',
  description: 'The world\'s largest searchable collection of declassified UAP/UFO documents, videos, sightings, and intelligence program records.',
  keywords: ['UAP', 'UFO', 'declassified', 'documents', 'FOIA', 'AARO', 'Blue Book', 'intelligence'],
  openGraph: {
    title: 'The UAP Archive',
    description: 'The world\'s largest searchable collection of declassified UAP/UFO documents.',
    type: 'website',
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className={`${inter.variable} h-full`}>
      <body className="min-h-full antialiased">
        <ClientLayout>{children}</ClientLayout>
      </body>
    </html>
  );
}
