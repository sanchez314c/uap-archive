'use client';

import { useRouter } from 'next/navigation';
import { useState, useEffect } from 'react';
import useSWR from 'swr';
import SearchBar from '@/components/SearchBar';
import StatCounter from '@/components/StatCounter';
import GlassCard from '@/components/GlassCard';
import SourceBadge from '@/components/SourceBadge';
import { fetcher, getStats, getSources } from '@/lib/api';
import type { StatsResponse } from '@/lib/types';

interface SourceItem {
  slug: string;
  name: string;
  document_count: number;
}

const FEATURED_DOCS = [
  {
    id: 'tic-tac-report',
    title: 'USS Nimitz "Tic Tac" Encounter Report',
    source: 'navy',
    date: '2004-11-14',
    type: 'document',
    pages: 13,
    description: 'Official Navy report on the 2004 USS Nimitz encounter with an unidentified aerial phenomenon off the coast of San Diego.',
  },
  {
    id: 'aaro-2024-report',
    title: 'AARO Historical Record Report Vol. 1',
    source: 'aaro',
    date: '2024-03-08',
    type: 'report',
    pages: 63,
    description: 'Full historical review of US government UAP investigations from 1945 to present.',
  },
  {
    id: 'blue-book-unknowns',
    title: 'Project Blue Book Unknowns Compilation',
    source: 'usaf',
    date: '1969-01-01',
    type: 'document',
    pages: 94,
    description: 'Complete list of 701 "unknown" cases from the USAF Project Blue Book investigation files.',
  },
  {
    id: 'pursue-paper',
    title: 'PURSUE Program Technical Assessment',
    source: 'dod',
    date: '2024-12-15',
    type: 'document',
    pages: 28,
    description: 'Declassified technical paper on the Pentagon PURSUE program for UAP detection and tracking.',
  },
];

const DocIcon = () => (
  <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
    <path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z" />
    <polyline points="14 2 14 8 20 8" />
    <line x1="16" y1="13" x2="8" y2="13" />
    <line x1="16" y1="17" x2="8" y2="17" />
  </svg>
);

const VideoIcon = () => (
  <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
    <polygon points="23 7 16 12 23 17 23 7" />
    <rect x="1" y="5" width="15" height="14" rx="2" ry="2" />
  </svg>
);

const EyeIcon = () => (
  <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
    <path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z" />
    <circle cx="12" cy="12" r="3" />
  </svg>
);

const FolderIcon = () => (
  <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
    <path d="M22 19a2 2 0 01-2 2H4a2 2 0 01-2-2V5a2 2 0 012-2h5l2 3h9a2 2 0 012 2z" />
  </svg>
);

const CalendarIcon = () => (
  <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
    <rect x="3" y="4" width="18" height="18" rx="2" ry="2" />
    <line x1="16" y1="2" x2="16" y2="6" />
    <line x1="8" y1="2" x2="8" y2="6" />
    <line x1="3" y1="10" x2="21" y2="10" />
  </svg>
);

export default function LandingPage() {
  const router = useRouter();
  const [searchValue, setSearchValue] = useState('');
  const { data: stats } = useSWR<StatsResponse>(getStats(), fetcher);
  const { data: sourcesData } = useSWR<{ sources: SourceItem[] }>(getSources(), fetcher);

  const topSources = (sourcesData?.sources || [])
    .filter((s: SourceItem) => s.document_count > 0 && s.slug !== 'MIXED')
    .sort((a: SourceItem, b: SourceItem) => b.document_count - a.document_count)
    .slice(0, 8);

  return (
    <div className="min-h-screen">
      {/* Hero */}
      <section className="ambient-gradient py-24 px-6 md:px-12">
        <div className="max-w-4xl mx-auto text-center">
          <h1 className="text-4xl md:text-5xl lg:text-6xl font-bold text-[var(--text-heading)] mb-4 leading-tight">
            The UAP Archive
          </h1>
          <p className="text-lg md:text-xl text-[var(--text-secondary)] mb-10 max-w-2xl mx-auto">
            The world's largest searchable collection of declassified UAP/UFO documents, videos, and intelligence records.
          </p>

          {/* Search */}
          <div className="max-w-2xl mx-auto mb-16">
            <SearchBar
              value={searchValue}
              onChange={setSearchValue}
              onSubmit={(q) => router.push(`/search?q=${encodeURIComponent(q)}`)}
              placeholder={`Search across ${stats ? stats.total_assets.toLocaleString() : '5,000+'} declassified documents...`}
              size="large"
            />
          </div>

          {/* Stats */}
          <div className="grid grid-cols-2 md:grid-cols-5 gap-8 max-w-3xl mx-auto">
            <StatCounter value={stats?.total_assets || 0} label="Documents" icon={<DocIcon />} />
            <StatCounter value={stats?.total_videos || 0} label="Videos" icon={<VideoIcon />} />
            <StatCounter value={stats?.total_sightings || 0} label="Sightings" icon={<EyeIcon />} />
            <StatCounter value={stats?.total_sources || 0} label="Sources" icon={<FolderIcon />} />
            <StatCounter value={78} label="Years" icon={<CalendarIcon />} suffix="+" />
          </div>
        </div>
      </section>

      {/* Featured Documents */}
      <section className="py-16 px-6 md:px-12">
        <div className="max-w-6xl mx-auto">
          <h2 className="text-2xl font-semibold text-[var(--text-heading)] mb-2">
            Featured Documents
          </h2>
          <p className="text-sm text-[var(--text-secondary)] mb-8">
            Key declassified records from the UAP intelligence community
          </p>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
            {FEATURED_DOCS.map((doc) => (
              <GlassCard key={doc.id} href={`/doc/${doc.id}`} className="p-5">
                <div className="flex items-center gap-2 mb-3">
                  <SourceBadge source={doc.source} />
                  <span className="text-xs text-[var(--text-dim)]">{doc.date}</span>
                </div>
                <h3 className="text-sm font-medium text-[var(--text-heading)] mb-2 line-clamp-2">
                  {doc.title}
                </h3>
                <p className="text-xs text-[var(--text-muted)] line-clamp-3 mb-3">
                  {doc.description}
                </p>
                <div className="text-xs text-[var(--text-dim)]">
                  {doc.pages} pages
                </div>
              </GlassCard>
            ))}
          </div>
        </div>
      </section>

      {/* Explore by Source */}
      <section className="py-16 px-6 md:px-12 border-t border-[var(--glass-border)]">
        <div className="max-w-6xl mx-auto">
          <h2 className="text-2xl font-semibold text-[var(--text-heading)] mb-2">
            Explore by Source
          </h2>
          <p className="text-sm text-[var(--text-secondary)] mb-8">
            Browse documents by originating agency or organization
          </p>

          <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
            {topSources.map((src: SourceItem) => (
              <GlassCard
                key={src.slug}
                href={`/browse?source=${src.slug}`}
                className="p-4 flex items-center gap-3"
              >
                <SourceBadge source={src.slug} size="md" />
                <div className="flex-1">
                  <div className="text-sm text-[var(--text-primary)]">{src.name}</div>
                  <div className="text-xs text-[var(--text-dim)]">{src.document_count} documents</div>
                </div>
              </GlassCard>
            ))}
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-[var(--glass-border)] py-12 px-6 md:px-12">
        <div className="max-w-6xl mx-auto flex flex-col md:flex-row items-center justify-between gap-4">
          <div className="text-center md:text-left">
            <div className="text-sm font-medium text-[var(--text-secondary)]">
              The UAP Archive
            </div>
            <div className="text-xs text-[var(--text-dim)] mt-1">
              Open-source intelligence research. All documents are public domain or FOIA releases.
            </div>
          </div>
          <div className="flex items-center gap-4 text-xs text-[var(--text-dim)]">
            <a href="/about" className="hover:text-[var(--accent-teal)] transition-colors">About</a>
            <a href="/about#methodology" className="hover:text-[var(--accent-teal)] transition-colors">Methodology</a>
            <a href="https://github.com" className="hover:text-[var(--accent-teal)] transition-colors" target="_blank" rel="noopener noreferrer">GitHub</a>
          </div>
        </div>
      </footer>
    </div>
  );
}
