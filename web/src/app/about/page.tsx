"use client";

import GlassCard from "@/components/GlassCard";

const DATA_PROVENANCE = [
  {
    source: "National Archives (NARA)",
    count: "543",
    dateRange: "1947-1969",
    method: "Digitized microfilm, bulk download",
  },
  {
    source: "CIA FOIA Reading Room",
    count: "487",
    dateRange: "1949-2023",
    method: "FOIA requests, online reading room",
  },
  {
    source: "FBI Vault",
    count: "312",
    dateRange: "1947-2020",
    method: "Public vault downloads",
  },
  {
    source: "Project Blue Book Archive",
    count: "412",
    dateRange: "1952-1969",
    method: "Fold3 digitization, NARA microfilm",
  },
  {
    source: "Department of Defense",
    count: "234",
    dateRange: "2004-2024",
    method: "FOIA releases, Congressional reports",
  },
  {
    source: "NSA Declassified",
    count: "156",
    dateRange: "1968-2019",
    method: "FOIA requests, MDR releases",
  },
  {
    source: "AARO Reports",
    count: "89",
    dateRange: "2022-2024",
    method: "Official publications, Congressional testimony",
  },
  {
    source: "US Navy",
    count: "67",
    dateRange: "2004-2024",
    method: "FOIA releases, official statements",
  },
  {
    source: "UK MoD",
    count: "98",
    dateRange: "1950-2009",
    method: "National Archives UK, public releases",
  },
  {
    source: "GEIPAN (France)",
    count: "42",
    dateRange: "1977-2023",
    method: "Official case database",
  },
  {
    source: "SCU Papers",
    count: "23",
    dateRange: "2018-2024",
    method: "Published research papers",
  },
];

export default function AboutPage() {
  return (
    <div className="min-h-screen p-6 md:p-8">
      <div className="max-w-4xl mx-auto">
        <h1 className="text-2xl font-bold text-[var(--text-heading)] mb-6">
          About The UAP Archive
        </h1>

        {/* Project description */}
        <div className="glass-card-static p-6 mb-8">
          <h2 className="text-lg font-semibold text-[var(--text-heading)] mb-3">
            Project Overview
          </h2>
          <div className="space-y-3 text-sm text-[var(--text-secondary)] leading-relaxed">
            <p>
              The UAP Archive is an open-source intelligence research platform
              that aggregates, indexes, and makes searchable the world's largest
              collection of declassified UAP/UFO documents from government
              agencies, military branches, and academic institutions.
            </p>
            <p>
              Every document in the archive is sourced from public records: FOIA
              releases, declassified government reports, Congressional
              testimony, and official publications. No classified material is
              hosted or referenced.
            </p>
            <p>
              The platform uses modern NLP and AI techniques to enable full-text
              search, semantic search, entity extraction, and cross-document
              analysis that would be impractical to perform manually across
              thousands of documents spanning eight decades.
            </p>
          </div>
        </div>

        {/* Methodology */}
        <div className="glass-card-static p-6 mb-8" id="methodology">
          <h2 className="text-lg font-semibold text-[var(--text-heading)] mb-3">
            Methodology
          </h2>
          <div className="space-y-3 text-sm text-[var(--text-secondary)] leading-relaxed">
            <p>
              <strong className="text-[var(--text-primary)]">
                Acquisition:
              </strong>{" "}
              Documents are collected from official government repositories,
              FOIA reading rooms, and established archives. Each document's
              provenance is recorded and verifiable.
            </p>
            <p>
              <strong className="text-[var(--text-primary)]">
                Processing:
              </strong>{" "}
              Raw documents undergo OCR (for scanned materials), text
              extraction, metadata normalization, and quality validation. SHA256
              hashes are computed for integrity verification.
            </p>
            <p>
              <strong className="text-[var(--text-primary)]">Indexing:</strong>{" "}
              Processed text is chunked and indexed for both literal (BM25) and
              semantic (vector embedding) search. Named entity recognition
              extracts people, places, dates, and organizations.
            </p>
            <p>
              <strong className="text-[var(--text-primary)]">Analysis:</strong>{" "}
              AI models identify cross-document patterns, contradictions, and
              anomalies. All AI-generated content is clearly labeled and
              includes source citations.
            </p>
          </div>
        </div>

        {/* Data provenance table */}
        <div className="glass-card-static p-6 mb-8">
          <h2 className="text-lg font-semibold text-[var(--text-heading)] mb-4">
            Data Provenance
          </h2>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-[var(--glass-border)]">
                  <th className="text-left py-2 pr-4 text-xs uppercase tracking-wider text-[var(--text-dim)] font-medium">
                    Source
                  </th>
                  <th className="text-right py-2 pr-4 text-xs uppercase tracking-wider text-[var(--text-dim)] font-medium">
                    Count
                  </th>
                  <th className="text-left py-2 pr-4 text-xs uppercase tracking-wider text-[var(--text-dim)] font-medium">
                    Date Range
                  </th>
                  <th className="text-left py-2 text-xs uppercase tracking-wider text-[var(--text-dim)] font-medium">
                    Method
                  </th>
                </tr>
              </thead>
              <tbody>
                {DATA_PROVENANCE.map((row) => (
                  <tr
                    key={row.source}
                    className="border-b border-[var(--glass-border)] last:border-0"
                  >
                    <td className="py-2.5 pr-4 text-[var(--text-primary)]">
                      {row.source}
                    </td>
                    <td className="py-2.5 pr-4 text-right text-[var(--text-secondary)] tabular-nums">
                      {row.count}
                    </td>
                    <td className="py-2.5 pr-4 text-[var(--text-secondary)] font-mono text-xs">
                      {row.dateRange}
                    </td>
                    <td className="py-2.5 text-[var(--text-muted)]">
                      {row.method}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {/* Data access / API */}
        <div className="glass-card-static p-6 mb-8" id="data-access">
          <h2 className="text-lg font-semibold text-[var(--text-heading)] mb-3">
            Data Access &amp; API
          </h2>
          <div className="space-y-3 text-sm text-[var(--text-secondary)] leading-relaxed">
            <p>
              The archive is machine-readable. Every page in this site is
              powered by a public REST API; researchers are welcome to use it
              directly for non-commercial research.
            </p>
            <div className="overflow-x-auto">
              <table className="w-full text-xs font-mono">
                <tbody>
                  {[
                    ["GET /api/search?q=...&mode=hybrid", "Full-text + semantic search"],
                    ["GET /api/browse?source=...&page=1", "Paginated document browser"],
                    ["GET /api/docs/{id}", "Document metadata, entities, text chunks"],
                    ["GET /api/docs/{id}/pdf", "Original PDF (range requests supported)"],
                    ["GET /api/sightings?shape=...&state=...", "Paginated sighting reports"],
                    ["GET /api/sightings/heatmap?resolution=1", "Geographic clusters"],
                    ["GET /api/timeline", "Dated documents and program events"],
                    ["GET /api/stats", "Corpus-wide counts"],
                  ].map(([ep, desc]) => (
                    <tr
                      key={ep}
                      className="border-b border-[var(--glass-border)] last:border-0"
                    >
                      <td className="py-2 pr-4 text-[var(--accent-teal)] whitespace-nowrap">
                        {ep}
                      </td>
                      <td className="py-2 text-[var(--text-muted)] font-sans">
                        {desc}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="text-xs text-[var(--text-dim)]">
              Base URL: https://uap-api.jasonpaulmichaels.co — rate limited to
              60 requests/minute (5/minute on /api/ask). Document permalinks
              accept a page parameter (/doc/&#123;id&#125;?page=N) and every
              document carries a SHA256 integrity hash for citation. For bulk
              access needs, open a GitHub issue.
            </p>
          </div>
        </div>

        {/* Legal disclaimer */}
        <div className="glass-card-static p-6 mb-8">
          <h2 className="text-lg font-semibold text-[var(--text-heading)] mb-3">
            Legal Disclaimer
          </h2>
          <div className="space-y-3 text-sm text-[var(--text-secondary)] leading-relaxed">
            <p>
              All documents in The UAP Archive are sourced from the public
              domain, Freedom of Information Act (FOIA) releases, or official
              government publications. No classified or restricted material is
              included.
            </p>
            <p>
              This platform is an independent research project and is not
              affiliated with, endorsed by, or connected to any government
              agency, military branch, or intelligence organization.
            </p>
            <p>
              AI-generated analyses are provided for research purposes and
              should not be taken as definitive conclusions. Users are
              encouraged to verify claims against primary sources.
            </p>
          </div>
        </div>

        {/* Links */}
        <div className="flex flex-col sm:flex-row gap-4">
          <GlassCard hoverable={true} className="p-5 flex-1">
            <a
              href="https://github.com/sanchez314c/uap-archive"
              target="_blank"
              rel="noopener noreferrer"
              className="flex items-center gap-3"
            >
              <svg
                width="24"
                height="24"
                viewBox="0 0 24 24"
                fill="var(--text-secondary)"
              >
                <path d="M12 0c-6.626 0-12 5.373-12 12 0 5.302 3.438 9.8 8.207 11.387.599.111.793-.261.793-.577v-2.234c-3.338.726-4.033-1.416-4.033-1.416-.546-1.387-1.333-1.756-1.333-1.756-1.089-.745.083-.729.083-.729 1.205.084 1.839 1.237 1.839 1.237 1.07 1.834 2.807 1.304 3.492.997.107-.775.418-1.305.762-1.604-2.665-.305-5.467-1.334-5.467-5.931 0-1.311.469-2.381 1.236-3.221-.124-.303-.535-1.524.117-3.176 0 0 1.008-.322 3.301 1.23.957-.266 1.983-.399 3.003-.404 1.02.005 2.047.138 3.006.404 2.291-1.552 3.297-1.23 3.297-1.23.653 1.653.242 2.874.118 3.176.77.84 1.235 1.911 1.235 3.221 0 4.609-2.807 5.624-5.479 5.921.43.372.823 1.102.823 2.222v3.293c0 .319.192.694.801.576 4.765-1.589 8.199-6.086 8.199-11.386 0-6.627-5.373-12-12-12z" />
              </svg>
              <div>
                <div className="text-sm font-medium text-[var(--text-heading)]">
                  GitHub
                </div>
                <div className="text-xs text-[var(--text-dim)]">
                  View source code
                </div>
              </div>
            </a>
          </GlassCard>

          <GlassCard hoverable={true} className="p-5 flex-1">
            <a href="/browse" className="flex items-center gap-3">
              <svg
                width="24"
                height="24"
                viewBox="0 0 24 24"
                fill="none"
                stroke="var(--text-secondary)"
                strokeWidth="1.5"
              >
                <rect x="3" y="3" width="7" height="7" />
                <rect x="14" y="3" width="7" height="7" />
                <rect x="3" y="14" width="7" height="7" />
                <rect x="14" y="14" width="7" height="7" />
              </svg>
              <div>
                <div className="text-sm font-medium text-[var(--text-heading)]">
                  Browse Archive
                </div>
                <div className="text-xs text-[var(--text-dim)]">
                  Explore the full collection
                </div>
              </div>
            </a>
          </GlassCard>
        </div>

        {/* Credits */}
        <div className="mt-12 text-center text-xs text-[var(--text-dim)]">
          <p>Built with Next.js, Tailwind CSS, and open-source AI tools.</p>
          <p className="mt-1">
            The UAP Archive is an open-source research project.
          </p>
        </div>
      </div>
    </div>
  );
}
