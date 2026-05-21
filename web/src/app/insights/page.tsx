'use client';

import GlassCard from '@/components/GlassCard';

const INSIGHT_TYPES = [
  {
    type: 'Patterns',
    icon: (
      <svg width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="var(--accent-teal)" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
        <polyline points="22 12 18 12 15 21 9 3 6 12 2 12" />
      </svg>
    ),
    description: 'Recurring themes across multiple sources and time periods. Common descriptions, behaviors, and physical characteristics identified by AI analysis.',
    color: 'var(--accent-teal)',
  },
  {
    type: 'Contradictions',
    icon: (
      <svg width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="var(--error)" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
        <circle cx="12" cy="12" r="10" />
        <line x1="15" y1="9" x2="9" y2="15" />
        <line x1="9" y1="9" x2="15" y2="15" />
      </svg>
    ),
    description: 'Conflicting accounts, disputed timelines, and contradictory official statements flagged across the document corpus.',
    color: 'var(--error)',
  },
  {
    type: 'Geographic Clusters',
    icon: (
      <svg width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="var(--accent-blue)" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
        <path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0118 0z" />
        <circle cx="12" cy="10" r="3" />
      </svg>
    ),
    description: 'Statistically significant concentrations of sighting reports. Correlation analysis with military installations, flight corridors, and geographic features.',
    color: 'var(--accent-blue)',
  },
  {
    type: 'Timeline Anomalies',
    icon: (
      <svg width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="var(--warning)" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
        <circle cx="12" cy="12" r="10" />
        <polyline points="12 6 12 12 16 14" />
      </svg>
    ),
    description: 'Unusual temporal patterns, activity spikes, and historically significant clustering of events that warrant further investigation.',
    color: 'var(--warning)',
  },
];

export default function InsightsPage() {
  return (
    <div className="min-h-screen p-6 md:p-8">
      <div className="max-w-4xl mx-auto">
        <h1 className="text-2xl font-bold text-[var(--text-heading)] mb-2">Insights</h1>
        <p className="text-sm text-[var(--text-secondary)] mb-8">
          AI-powered analysis of the UAP document corpus
        </p>

        {/* Status banner */}
        <div className="glass-card-static p-6 mb-8 text-center">
          <div className="flex items-center justify-center gap-3 mb-3">
            <div className="w-3 h-3 rounded-full bg-[var(--warning)] animate-pulse" />
            <span className="text-sm font-medium text-[var(--text-heading)]">
              Processing In Progress
            </span>
          </div>
          <p className="text-sm text-[var(--text-secondary)] max-w-lg mx-auto">
            AI-powered insights will appear here once document processing is complete.
            The system analyzes patterns, contradictions, and anomalies across the entire archive.
          </p>
        </div>

        {/* Insight type cards */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {INSIGHT_TYPES.map((insight) => (
            <GlassCard key={insight.type} hoverable={false} className="p-6">
              <div className="mb-4">{insight.icon}</div>
              <h3 className="text-lg font-medium text-[var(--text-heading)] mb-2">
                {insight.type}
              </h3>
              <p className="text-sm text-[var(--text-secondary)] leading-relaxed">
                {insight.description}
              </p>
              <div className="mt-4 flex items-center gap-2 text-xs text-[var(--text-dim)]">
                <div className="w-2 h-2 rounded-full" style={{ backgroundColor: insight.color }} />
                Pending analysis
              </div>
            </GlassCard>
          ))}
        </div>

        {/* How it works */}
        <div className="mt-12">
          <h2 className="text-lg font-semibold text-[var(--text-heading)] mb-4">How It Works</h2>
          <div className="glass-card-static p-6">
            <div className="space-y-4 text-sm text-[var(--text-secondary)]">
              <div className="flex gap-3">
                <div className="w-6 h-6 rounded-full bg-[var(--accent-teal-dim)] flex items-center justify-center flex-shrink-0 text-xs text-[var(--accent-teal)] font-medium">1</div>
                <p>Documents are ingested, OCR-processed, and chunked into semantic units.</p>
              </div>
              <div className="flex gap-3">
                <div className="w-6 h-6 rounded-full bg-[var(--accent-teal-dim)] flex items-center justify-center flex-shrink-0 text-xs text-[var(--accent-teal)] font-medium">2</div>
                <p>Vector embeddings are generated for each chunk, enabling semantic search and clustering.</p>
              </div>
              <div className="flex gap-3">
                <div className="w-6 h-6 rounded-full bg-[var(--accent-teal-dim)] flex items-center justify-center flex-shrink-0 text-xs text-[var(--accent-teal)] font-medium">3</div>
                <p>LLM-powered analysis identifies patterns, contradictions, and anomalies across the corpus.</p>
              </div>
              <div className="flex gap-3">
                <div className="w-6 h-6 rounded-full bg-[var(--accent-teal-dim)] flex items-center justify-center flex-shrink-0 text-xs text-[var(--accent-teal)] font-medium">4</div>
                <p>Results are surfaced as insight cards with confidence scores and source citations.</p>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
