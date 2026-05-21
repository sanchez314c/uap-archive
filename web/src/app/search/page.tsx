'use client';

import { useState, Suspense } from 'react';
import { useSearchParams } from 'next/navigation';
import useSWR from 'swr';
import { useAppStore } from '@/lib/store';
import { searchLiteral, searchSemantic, askAI, fetcher } from '@/lib/api';
import type { SearchResult, AIAnswer, PaginatedResponse } from '@/lib/types';
import SearchBar from '@/components/SearchBar';
import GlassCard from '@/components/GlassCard';
import SourceBadge from '@/components/SourceBadge';
import { SkeletonCard } from '@/components/Skeleton';

function SearchContent() {
  const params = useSearchParams();
  const initialQ = params.get('q') || '';
  const { searchTab, setSearchTab } = useAppStore();
  const [query, setQuery] = useState(initialQ);
  const [submitted, setSubmitted] = useState(initialQ);
  const [page, setPage] = useState(1);

  const searchUrl = submitted
    ? searchTab === 'literal'
      ? searchLiteral(submitted, page)
      : searchTab === 'semantic'
      ? searchSemantic(submitted, page)
      : null
    : null;

  const aiUrl = submitted && searchTab === 'ai' ? askAI(submitted) : null;

  interface RawSearchResult {
    chunk_id: string | null;
    asset_id: string;
    asset_title: string | null;
    asset_type: string;
    source_slug: string;
    page_number: number | null;
    text: string;
    rank: number;
    score: number;
  }
  const { data: rawResults, isLoading: searchLoading } = useSWR<{ results: RawSearchResult[]; total: number; mode: string; query: string }>(
    searchUrl,
    fetcher
  );
  const results = rawResults ? {
    items: rawResults.results.map((r) => ({
      asset_id: r.asset_id,
      title: r.asset_title || r.text || 'Untitled',
      source: r.source_slug,
      source_slug: r.source_slug,
      chunk_text: r.text || '',
      page_number: r.page_number,
      score: r.rank || r.score || 0,
      highlights: [] as string[],
    })),
    total: rawResults.total,
    page: 1,
    page_size: 50,
    pages: 1,
  } : undefined;

  const { data: aiAnswer, isLoading: aiLoading } = useSWR<AIAnswer>(
    aiUrl,
    fetcher
  );

  const handleSubmit = (q: string) => {
    setSubmitted(q);
    setPage(1);
  };

  const tabs = [
    { key: 'literal' as const, label: 'Literal' },
    { key: 'semantic' as const, label: 'Semantic' },
    { key: 'ai' as const, label: 'Ask AI' },
  ];

  return (
    <div className="min-h-screen p-6 md:p-8">
      <div className="max-w-4xl mx-auto">
        <h1 className="text-2xl font-bold text-[var(--text-heading)] mb-6">Search</h1>

        <SearchBar
          value={query}
          onChange={setQuery}
          onSubmit={handleSubmit}
          placeholder="Search across 1,000+ declassified documents..."
          autoFocus
          className="mb-6"
        />

        {/* Tabs */}
        <div className="flex items-center gap-1 mb-8 border-b border-[var(--glass-border)]">
          {tabs.map((tab) => (
            <button
              key={tab.key}
              onClick={() => setSearchTab(tab.key)}
              className={`px-4 py-2.5 text-sm font-medium transition-colors border-b-2 -mb-px ${
                searchTab === tab.key
                  ? 'border-[var(--accent-teal)] text-[var(--accent-teal)]'
                  : 'border-transparent text-[var(--text-secondary)] hover:text-[var(--text-primary)]'
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>

        {/* Empty state */}
        {!submitted && (
          <div className="glass-card-static p-16 text-center">
            <div className="text-[var(--text-dim)] mb-4">
              <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1" className="mx-auto">
                <circle cx="11" cy="11" r="8" />
                <path d="M21 21l-4.35-4.35" />
              </svg>
            </div>
            <p className="text-[var(--text-secondary)] mb-1">Search across 1,000+ declassified documents</p>
            <p className="text-xs text-[var(--text-dim)]">
              Try: "Tic Tac encounter", "Blue Book unknowns", "metamaterials analysis"
            </p>
          </div>
        )}

        {/* Search Results (Literal / Semantic) */}
        {submitted && searchTab !== 'ai' && (
          <div className="space-y-4">
            {searchLoading && (
              <>
                <SkeletonCard />
                <SkeletonCard />
                <SkeletonCard />
              </>
            )}

            {results && results.items.length === 0 && (
              <div className="glass-card-static p-8 text-center">
                <p className="text-[var(--text-secondary)]">No results for "{submitted}"</p>
                <p className="text-xs text-[var(--text-dim)] mt-1">Try different keywords or switch to semantic search</p>
              </div>
            )}

            {results && results.items.map((result, i) => (
              <GlassCard key={`${result.asset_id}-${i}`} href={`/doc/${result.asset_id}`} className="p-5">
                <div className="flex items-center gap-2 mb-2">
                  <SourceBadge source={result.source_slug} />
                  {result.page_number && (
                    <span className="text-xs text-[var(--text-dim)]">Page {result.page_number}</span>
                  )}
                  <span className="text-xs text-[var(--text-dim)] ml-auto">
                    {(result.score * 100).toFixed(0)}% match
                  </span>
                </div>
                <h3 className="text-sm font-medium text-[var(--text-heading)] mb-2">
                  {result.title}
                </h3>
                <p className="text-sm text-[var(--text-secondary)] leading-relaxed">
                  {result.highlights.length > 0 ? (
                    <span dangerouslySetInnerHTML={{
                      __html: result.highlights[0]
                        .replace(/<mark>/g, '<mark class="bg-[var(--accent-teal-dim)] text-[var(--accent-teal)] rounded px-0.5">')
                    }} />
                  ) : (
                    result.chunk_text
                  )}
                </p>
              </GlassCard>
            ))}
          </div>
        )}

        {/* AI Answer */}
        {submitted && searchTab === 'ai' && (
          <div>
            {aiLoading && (
              <div className="glass-card-static p-6">
                <div className="flex items-center gap-3 mb-4">
                  <div className="w-6 h-6 rounded-full bg-[var(--accent-teal-dim)] flex items-center justify-center">
                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="var(--accent-teal)" strokeWidth="2">
                      <path d="M12 2L2 7l10 5 10-5-10-5z" />
                      <path d="M2 17l10 5 10-5" />
                    </svg>
                  </div>
                  <span className="text-sm text-[var(--text-secondary)]">Analyzing documents...</span>
                </div>
                <div className="space-y-2">
                  <div className="skeleton h-4 w-full" />
                  <div className="skeleton h-4 w-5/6" />
                  <div className="skeleton h-4 w-3/4" />
                </div>
              </div>
            )}

            {aiAnswer && (
              <div className="glass-card-static p-6">
                <div className="flex items-center gap-3 mb-4">
                  <div className="w-6 h-6 rounded-full bg-[var(--accent-teal-dim)] flex items-center justify-center">
                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="var(--accent-teal)" strokeWidth="2">
                      <path d="M12 2L2 7l10 5 10-5-10-5z" />
                      <path d="M2 17l10 5 10-5" />
                    </svg>
                  </div>
                  <span className="text-sm font-medium text-[var(--text-heading)]">AI Analysis</span>
                  <span className="text-xs text-[var(--text-dim)]">{aiAnswer.model}</span>
                </div>
                <div className="text-sm text-[var(--text-primary)] leading-relaxed whitespace-pre-wrap mb-4">
                  {aiAnswer.answer}
                </div>
                {aiAnswer.citations.length > 0 && (
                  <div className="border-t border-[var(--glass-border)] pt-4 mt-4">
                    <h4 className="text-xs uppercase tracking-wider text-[var(--text-dim)] mb-3">
                      Citations
                    </h4>
                    <div className="space-y-2">
                      {aiAnswer.citations.map((cite, i) => (
                        <a
                          key={i}
                          href={`/doc/${cite.asset_id}`}
                          className="block text-xs text-[var(--text-secondary)] hover:text-[var(--accent-teal)] transition-colors"
                        >
                          [{i + 1}] {cite.title}
                          {cite.page && `, p.${cite.page}`}
                        </a>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            )}

            {!aiLoading && !aiAnswer && submitted && (
              <div className="glass-card-static p-8 text-center">
                <p className="text-[var(--text-secondary)]">AI analysis requires the backend to be running.</p>
                <p className="text-xs text-[var(--text-dim)] mt-1">
                  Start the API server to enable AI-powered search.
                </p>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

export default function SearchPage() {
  return (
    <Suspense fallback={<div className="min-h-screen p-8"><SkeletonCard /></div>}>
      <SearchContent />
    </Suspense>
  );
}
