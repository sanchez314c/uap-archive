"use client";

import { use, useState, Suspense } from "react";
import { useSearchParams } from "next/navigation";
import useSWR from "swr";
import { fetcher, apiUrl } from "@/lib/api";
import SourceBadge from "@/components/SourceBadge";
import { SkeletonCard } from "@/components/Skeleton";

const SITE_URL = "https://uap.jasonpaulmichaels.co";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:47143/api";

// ── Raw API shape ─────────────────────────────────────────────────────────────

interface RawChunk {
  id: string;
  asset_id: string;
  chunk_index: number;
  text: string;
  page_number: number | null;
  token_count: number;
}

interface RawEntity {
  id: string;
  name: string;
  canonical_name: string;
  entity_type: string;
  description: string | null;
}

interface RawDocResponse {
  id: string;
  title: string | null;
  filename: string;
  source_slug: string;
  asset_type: string; // 'pdf' | 'video' | 'markdown' | etc.
  date_estimated: string | null;
  summary: string | null;
  file_sha256: string | null;
  classification: string | null;
  page_count: number | null;
  chunks: RawChunk[] | null;
  entities: RawEntity[] | null;
  created_at: string;
  updated_at: string;
}

// ── Display shape (mapped from raw) ──────────────────────────────────────────

interface DocDisplay {
  id: string;
  title: string;
  source_slug: string;
  assetType: string;
  date: string | null;
  summary: string | null;
  sha256: string | null;
  classification: string | null;
  pageCount: number | null;
  chunks: RawChunk[];
  entities: RawEntity[];
  pdfUrl: string;
  isPdf: boolean;
  createdAt: string;
}

// ── Helpers ───────────────────────────────────────────────────────────────────

function formatFilename(filename: string): string {
  return filename
    .replace(/\.[^.]+$/, "") // strip extension
    .replace(/[_-]+/g, " ") // underscores/hyphens → spaces
    .replace(/\b\w/g, (c) => c.toUpperCase()); // title-case
}

function mapRawDoc(raw: RawDocResponse): DocDisplay {
  const title = raw.title?.trim() ? raw.title : formatFilename(raw.filename);

  const pdfUrl = `${API_URL}/docs/${raw.id}/pdf`;

  return {
    id: raw.id,
    title,
    source_slug: raw.source_slug,
    assetType: raw.asset_type,
    date: raw.date_estimated,
    summary: raw.summary,
    sha256: raw.file_sha256,
    classification: raw.classification,
    pageCount: raw.page_count,
    chunks: raw.chunks ?? [],
    entities: raw.entities ?? [],
    pdfUrl,
    isPdf: raw.asset_type === "pdf",
    createdAt: raw.created_at,
  };
}

function formatDate(dateStr: string | null): string {
  if (!dateStr) return "Unknown";
  try {
    return new Date(dateStr).toLocaleDateString("en-US", {
      year: "numeric",
      month: "long",
      day: "numeric",
    });
  } catch {
    return dateStr;
  }
}

// ── Entity type colors ────────────────────────────────────────────────────────

const ENTITY_TYPE_COLORS: Record<string, string> = {
  person: "bg-purple-500/15 text-purple-300",
  organization: "bg-blue-500/15 text-blue-300",
  location: "bg-green-500/15 text-green-300",
  date: "bg-yellow-500/15 text-yellow-300",
  program: "bg-teal-500/15 text-teal-300",
  aircraft: "bg-orange-500/15 text-orange-300",
  event: "bg-red-500/15 text-red-300",
};

function entityTypeColor(type: string): string {
  return (
    ENTITY_TYPE_COLORS[type.toLowerCase()] ??
    "bg-[rgba(156,163,175,0.15)] text-[#9ca3af]"
  );
}

// ── Sub-components ────────────────────────────────────────────────────────────

function DownloadButton({
  url,
  className = "",
}: {
  url: string;
  className?: string;
}) {
  return (
    <a
      href={url}
      target="_blank"
      rel="noopener noreferrer"
      className={`inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-[var(--accent-teal-dim)] text-[var(--accent-teal)] text-sm font-medium hover:bg-[var(--accent-teal)] hover:text-white transition-colors ${className}`}
    >
      <svg
        width="15"
        height="15"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="2"
      >
        <path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4" />
        <polyline points="7 10 12 15 17 10" />
        <line x1="12" y1="15" x2="12" y2="3" />
      </svg>
      Download PDF
    </a>
  );
}

function buildCitation(doc: DocDisplay, page: number | null): string {
  const year = doc.date ? new Date(doc.date).getFullYear() : "n.d.";
  const permalink = `${SITE_URL}/doc/${doc.id}${page ? `?page=${page}` : ""}`;
  const pagePart = page ? `, p. ${page}` : "";
  const hashPart = doc.sha256 ? ` SHA256: ${doc.sha256.slice(0, 12)}.` : "";
  return `${doc.title}${pagePart}. ${doc.source_slug}, ${year}. The UAP Archive. ${permalink}.${hashPart}`;
}

function CiteButton({ doc, page }: { doc: DocDisplay; page: number | null }) {
  const [copied, setCopied] = useState(false);

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(buildCitation(doc, page));
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      /* clipboard unavailable (non-secure context) */
    }
  };

  return (
    <button
      onClick={copy}
      className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-[var(--glass-bg)] border border-[var(--glass-border)] text-[var(--text-secondary)] text-sm font-medium hover:text-[var(--accent-teal)] hover:border-[var(--accent-teal)] transition-colors"
      title="Copy a citation with permalink and integrity hash"
    >
      <svg
        width="15"
        height="15"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="2"
      >
        <rect x="9" y="9" width="13" height="13" rx="2" ry="2" />
        <path d="M5 15H4a2 2 0 01-2-2V4a2 2 0 012-2h9a2 2 0 012 2v1" />
      </svg>
      {copied ? "Citation copied" : "Cite"}
    </button>
  );
}

function MetadataRow({
  label,
  value,
}: {
  label: string;
  value: React.ReactNode;
}) {
  return (
    <div>
      <div className="text-[10px] uppercase tracking-wider text-[var(--text-dim)] mb-0.5">
        {label}
      </div>
      <div className="text-sm text-[var(--text-primary)]">{value}</div>
    </div>
  );
}

function EntitiesPanel({ entities }: { entities: RawEntity[] }) {
  if (entities.length === 0) return null;
  return (
    <div className="glass-card-static p-5">
      <h3 className="text-xs uppercase tracking-wider text-[var(--text-dim)] mb-3 font-medium">
        Entities ({entities.length})
      </h3>
      <div className="flex flex-wrap gap-1.5">
        {entities.map((e) => (
          <span
            key={e.id}
            title={e.description ?? e.entity_type}
            className={`text-xs px-2 py-0.5 rounded-full font-medium ${entityTypeColor(e.entity_type)}`}
          >
            {e.canonical_name || e.name}
          </span>
        ))}
      </div>
    </div>
  );
}

function ChunksPanel({
  chunks,
  onJump,
}: {
  chunks: RawChunk[];
  onJump?: (page: number) => void;
}) {
  const [expanded, setExpanded] = useState<Set<string>>(new Set());

  if (chunks.length === 0) return null;

  const toggle = (id: string) =>
    setExpanded((prev) => {
      const next = new Set(prev);
      if (next.has(id)) {
        next.delete(id);
      } else {
        next.add(id);
      }
      return next;
    });

  return (
    <div className="glass-card-static p-5">
      <h3 className="text-xs uppercase tracking-wider text-[var(--text-dim)] mb-3 font-medium">
        Text Chunks ({chunks.length})
      </h3>
      <div className="space-y-1.5 max-h-[400px] overflow-y-auto pr-1">
        {chunks.map((chunk) => {
          const open = expanded.has(chunk.id);
          const preview = chunk.text.slice(0, 120);
          const hasMore = chunk.text.length > 120;

          return (
            <div
              key={chunk.id}
              className="rounded-lg bg-[var(--bg-surface)] border border-[var(--glass-border)]"
            >
              <button
                onClick={() => toggle(chunk.id)}
                className="w-full text-left px-3 py-2 flex items-start justify-between gap-2 hover:bg-[var(--glass-bg)] transition-colors rounded-lg"
              >
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2 mb-1">
                    <span className="text-[10px] text-[var(--accent-teal)] font-mono">
                      #{chunk.chunk_index + 1}
                    </span>
                    {chunk.page_number != null &&
                      (onJump ? (
                        <span
                          role="button"
                          tabIndex={0}
                          onClick={(e) => {
                            e.stopPropagation();
                            onJump(chunk.page_number!);
                          }}
                          onKeyDown={(e) => {
                            if (e.key === "Enter" || e.key === " ") {
                              e.stopPropagation();
                              onJump(chunk.page_number!);
                            }
                          }}
                          title="Jump PDF viewer to this page"
                          className="text-[10px] text-[var(--accent-teal)] hover:underline cursor-pointer"
                        >
                          p.{chunk.page_number}
                        </span>
                      ) : (
                        <span className="text-[10px] text-[var(--text-dim)]">
                          p.{chunk.page_number}
                        </span>
                      ))}
                    <span className="text-[10px] text-[var(--text-dim)]">
                      {chunk.token_count}t
                    </span>
                  </div>
                  <p className="text-xs text-[var(--text-secondary)] leading-relaxed">
                    {open ? chunk.text : preview}
                    {!open && hasMore && (
                      <span className="text-[var(--text-dim)]">…</span>
                    )}
                  </p>
                </div>
                {hasMore && (
                  <svg
                    width="12"
                    height="12"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2"
                    className={`flex-shrink-0 mt-1 text-[var(--text-dim)] transition-transform ${open ? "rotate-180" : ""}`}
                  >
                    <polyline points="6 9 12 15 18 9" />
                  </svg>
                )}
              </button>
            </div>
          );
        })}
      </div>
    </div>
  );
}

function AssetTypeIcon({ type }: { type: string }) {
  switch (type) {
    case "video":
      return (
        <svg
          width="48"
          height="48"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="0.75"
        >
          <polygon points="23 7 16 12 23 17 23 7" />
          <rect x="1" y="5" width="15" height="14" rx="2" ry="2" />
        </svg>
      );
    case "markdown":
    case "text":
      return (
        <svg
          width="48"
          height="48"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="0.75"
        >
          <path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z" />
          <polyline points="14 2 14 8 20 8" />
          <line x1="16" y1="13" x2="8" y2="13" />
          <line x1="16" y1="17" x2="8" y2="17" />
        </svg>
      );
    default:
      return (
        <svg
          width="48"
          height="48"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="0.75"
        >
          <path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z" />
          <polyline points="14 2 14 8 20 8" />
          <line x1="16" y1="13" x2="8" y2="13" />
          <line x1="16" y1="17" x2="8" y2="17" />
          <polyline points="10 9 9 9 8 9" />
        </svg>
      );
  }
}

// ── Loading skeleton ──────────────────────────────────────────────────────────

function LoadingSkeleton() {
  return (
    <div className="min-h-screen p-6 md:p-8">
      <div className="max-w-7xl mx-auto">
        {/* Top bar skeleton */}
        <div className="flex items-center justify-between mb-6">
          <div className="flex items-center gap-3">
            <div className="skeleton h-7 w-64" />
            <div className="skeleton h-5 w-14 rounded-full" />
          </div>
          <div className="skeleton h-9 w-32 rounded-lg" />
        </div>

        <div className="flex gap-6">
          {/* Main content */}
          <div className="flex-1">
            <div className="glass-card-static p-2 h-[700px]">
              <div className="skeleton h-full w-full rounded-lg" />
            </div>
          </div>
          {/* Sidebar */}
          <div className="w-80 hidden lg:block flex-shrink-0 space-y-4">
            <SkeletonCard />
            <SkeletonCard />
          </div>
        </div>
      </div>
    </div>
  );
}

// ── Error state ───────────────────────────────────────────────────────────────

function ErrorState({ id }: { id: string }) {
  return (
    <div className="min-h-screen p-6 md:p-8">
      <div className="max-w-4xl mx-auto">
        <div className="glass-card-static p-12 text-center">
          <div className="text-[var(--text-dim)] mb-4">
            <svg
              width="48"
              height="48"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="1"
              className="mx-auto"
            >
              <path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z" />
              <polyline points="14 2 14 8 20 8" />
              <line x1="12" y1="9" x2="12" y2="13" strokeWidth="2" />
              <circle
                cx="12"
                cy="17"
                r="0.5"
                fill="currentColor"
                strokeWidth="2"
              />
            </svg>
          </div>
          <h2 className="text-lg text-[var(--text-heading)] mb-2">
            Document Not Found
          </h2>
          <p className="text-sm text-[var(--text-secondary)] mb-1">
            This document may not exist or the API server is unreachable.
          </p>
          <p className="text-xs text-[var(--text-dim)] font-mono mt-3">
            ID: {id}
          </p>
        </div>
      </div>
    </div>
  );
}

// ── Main page ─────────────────────────────────────────────────────────────────

function DocumentContent({ id }: { id: string }) {
  const searchParams = useSearchParams();
  const urlPage = Number(searchParams.get("page")) || null;
  const [pdfPage, setPdfPage] = useState<number | null>(urlPage);

  const {
    data: raw,
    error,
    isLoading,
  } = useSWR<RawDocResponse>(apiUrl(`docs/${id}`), fetcher);

  if (isLoading) return <LoadingSkeleton />;
  if (error || !raw) return <ErrorState id={id} />;

  const doc = mapRawDoc(raw);
  const hasSidebar = doc.entities.length > 0 || doc.chunks.length > 0;

  return (
    <div className="min-h-screen p-6 md:p-8">
      <div className="max-w-7xl mx-auto">
        {/* ── Top bar ── */}
        <div className="flex items-start justify-between gap-4 mb-6">
          <div className="flex items-center gap-3 min-w-0 flex-wrap">
            <h1 className="text-xl font-bold text-[var(--text-heading)] leading-tight">
              {doc.title}
            </h1>
            <SourceBadge source={doc.source_slug} size="md" />
            {doc.classification &&
              doc.classification.toLowerCase() !== "unclassified" && (
                <span className="text-xs px-2 py-0.5 rounded-full bg-red-500/15 text-red-400 font-medium">
                  {doc.classification}
                </span>
              )}
          </div>
          <div className="flex items-center gap-2 flex-shrink-0">
            <CiteButton doc={doc} page={pdfPage} />
            <DownloadButton url={doc.pdfUrl} />
          </div>
        </div>

        {/* ── Layout ── */}
        <div className="flex gap-6 items-start">
          {/* ── Main content ── */}
          <div className="flex-1 min-w-0 space-y-4">
            {doc.isPdf ? (
              /* PDF iframe */
              <div className="glass-card-static overflow-hidden">
                <div className="border-b border-[var(--glass-border)] px-4 py-2.5 flex items-center gap-2">
                  <svg
                    width="14"
                    height="14"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2"
                    className="text-[var(--accent-teal)]"
                  >
                    <path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z" />
                    <polyline points="14 2 14 8 20 8" />
                  </svg>
                  <span className="text-xs text-[var(--text-secondary)] font-medium">
                    PDF Viewer
                  </span>
                  {pdfPage != null && (
                    <span className="text-xs text-[var(--accent-teal)]">
                      → page {pdfPage}
                    </span>
                  )}
                  <span className="ml-auto text-xs text-[var(--text-dim)]">
                    {doc.pageCount ? `${doc.pageCount} pages` : ""}
                  </span>
                </div>
                <iframe
                  key={pdfPage ?? "start"}
                  src={
                    pdfPage != null
                      ? `${doc.pdfUrl}#page=${pdfPage}`
                      : doc.pdfUrl
                  }
                  className="w-full h-[700px] rounded-b-xl"
                  title={doc.title}
                />
              </div>
            ) : (
              /* Non-PDF asset card */
              <div className="glass-card-static p-10 flex flex-col items-center justify-center min-h-[340px]">
                <div className="text-[var(--text-dim)] mb-5">
                  <AssetTypeIcon type={doc.assetType} />
                </div>
                <h3 className="text-base font-semibold text-[var(--text-heading)] mb-1 text-center">
                  {doc.title}
                </h3>
                <p className="text-sm text-[var(--text-dim)] mb-1 capitalize">
                  {doc.assetType} file
                </p>
                {doc.summary && (
                  <p className="text-sm text-[var(--text-secondary)] text-center max-w-lg mt-4 leading-relaxed">
                    {doc.summary}
                  </p>
                )}
              </div>
            )}

            {/* Summary card — show below viewer if present */}
            {doc.summary && (
              <div className="glass-card-static p-5">
                <h3 className="text-xs uppercase tracking-wider text-[var(--text-dim)] mb-3 font-medium">
                  Summary
                </h3>
                <p className="text-sm text-[var(--text-secondary)] leading-relaxed">
                  {doc.summary}
                </p>
              </div>
            )}
          </div>

          {/* ── Right sidebar ── */}
          <div className="w-80 hidden lg:block flex-shrink-0 space-y-4">
            {/* Metadata */}
            <div className="glass-card-static p-5">
              <h3 className="text-xs uppercase tracking-wider text-[var(--text-dim)] mb-4 font-medium">
                Document Metadata
              </h3>
              <div className="space-y-3">
                <MetadataRow label="Source" value={doc.source_slug} />
                <MetadataRow label="Date" value={formatDate(doc.date)} />
                {doc.pageCount != null && (
                  <MetadataRow label="Pages" value={doc.pageCount} />
                )}
                <MetadataRow
                  label="Classification"
                  value={doc.classification || "Unclassified"}
                />
                <MetadataRow label="Type" value={doc.assetType.toUpperCase()} />
                {doc.sha256 && (
                  <div>
                    <div className="text-[10px] uppercase tracking-wider text-[var(--text-dim)] mb-0.5">
                      SHA256
                    </div>
                    <div className="text-[10px] text-[var(--text-muted)] font-mono break-all leading-relaxed">
                      {doc.sha256}
                    </div>
                  </div>
                )}
              </div>
            </div>

            {/* Entities */}
            <EntitiesPanel entities={doc.entities} />

            {/* Chunks */}
            <ChunksPanel chunks={doc.chunks} onJump={setPdfPage} />

            {/* Fallback when no enrichment data */}
            {!hasSidebar && (
              <div className="glass-card-static p-5">
                <h3 className="text-xs uppercase tracking-wider text-[var(--text-dim)] mb-3 font-medium">
                  Text Extraction
                </h3>
                <p className="text-xs text-[var(--text-muted)] leading-relaxed">
                  No extracted text chunks available for this document. Indexing
                  may still be in progress.
                </p>
              </div>
            )}
          </div>
        </div>

        {/* ── Mobile sidebar: entities + chunks below main content ── */}
        <div className="lg:hidden mt-6 space-y-4">
          <div className="glass-card-static p-5">
            <h3 className="text-xs uppercase tracking-wider text-[var(--text-dim)] mb-4 font-medium">
              Document Metadata
            </h3>
            <div className="grid grid-cols-2 gap-3">
              <MetadataRow label="Source" value={doc.source_slug} />
              <MetadataRow label="Date" value={formatDate(doc.date)} />
              {doc.pageCount != null && (
                <MetadataRow label="Pages" value={doc.pageCount} />
              )}
              <MetadataRow label="Type" value={doc.assetType.toUpperCase()} />
            </div>
          </div>
          <EntitiesPanel entities={doc.entities} />
          <ChunksPanel chunks={doc.chunks} onJump={setPdfPage} />
        </div>
      </div>
    </div>
  );
}

export default function DocumentPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = use(params);
  return (
    <Suspense fallback={<LoadingSkeleton />}>
      <DocumentContent id={id} />
    </Suspense>
  );
}
