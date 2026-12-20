"use client";

import { useState, Suspense } from "react";
import { useSearchParams } from "next/navigation";
import useSWR from "swr";
import { useAppStore } from "@/lib/store";
import { getAssets, fetcher } from "@/lib/api";
import type { Asset } from "@/lib/types";
import GlassCard from "@/components/GlassCard";
import SourceBadge from "@/components/SourceBadge";
import FilterPanel from "@/components/FilterPanel";
import Pagination from "@/components/Pagination";
import { SkeletonGrid } from "@/components/Skeleton";
import DocThumbnail from "@/components/DocThumbnail";
import PdfLightbox from "@/components/PdfLightbox";

interface RawBrowseItem {
  id: string;
  filename: string;
  title: string | null;
  asset_type: string;
  doc_type: string | null;
  source_slug: string;
  date_estimated: string | null;
  date_precision: string;
  file_size_bytes: number;
  page_count: number | null;
  duration_seconds: number | null;
  classification: string;
  processing_status: string;
  summary: string | null;
  created_at: string;
}

interface RawBrowseResponse {
  total: number;
  page: number;
  per_page: number;
  pages: number;
  items: RawBrowseItem[];
}

function cleanFilename(filename: string): string {
  return filename
    .replace(/\.[^.]+$/, "")
    .replace(/[-_]+/g, " ")
    .replace(/([a-z])([A-Z])/g, "$1 $2")
    .replace(/\b\w/g, (c) => c.toUpperCase())
    .slice(0, 80);
}

function mapAssetType(raw: string): Asset["type"] {
  if (raw === "pdf" || raw === "markdown" || raw === "text" || raw === "html")
    return "document";
  if (raw === "video") return "video";
  if (raw === "image") return "image";
  if (raw === "data" || raw === "zip") return "report";
  return "document";
}

function BrowseContent() {
  const searchParams = useSearchParams();
  const initialSource = searchParams.get("source");
  const {
    viewMode,
    setViewMode,
    selectedSource,
    setSelectedSource,
    dateRange,
  } = useAppStore();
  const [page, setPage] = useState(1);
  const [selectedTypes, setSelectedTypes] = useState<string[]>([]);
  const [selectedClassifications, setSelectedClassifications] = useState<
    string[]
  >([]);
  const [lightbox, setLightbox] = useState<{ id: string; title: string } | null>(
    null,
  );

  if (initialSource && !selectedSource) {
    setSelectedSource(initialSource);
  }

  const filters: Record<string, string> = {};
  if (selectedSource) filters.source = selectedSource;
  if (selectedTypes.length) filters.asset_type = selectedTypes.join(",");
  if (selectedClassifications.length)
    filters.classification = selectedClassifications.join(",");
  if (dateRange[0])
    filters.date_from = dateRange[0].toISOString().split("T")[0];
  if (dateRange[1])
    filters.date_to = dateRange[1].toISOString().split("T")[0];

  const {
    data: rawData,
    error,
    isLoading,
  } = useSWR<RawBrowseResponse>(getAssets(page, 20, filters), fetcher);

  const items = (rawData?.items || []).map((r) => ({
    id: r.id,
    title: r.title || cleanFilename(r.filename),
    source_slug: r.source_slug,
    date: r.date_estimated,
    type: mapAssetType(r.asset_type),
    classification: r.classification,
    page_count: r.page_count,
    duration: r.duration_seconds,
    description: r.summary,
  }));

  const data = rawData
    ? {
        items,
        total: rawData.total,
        page: rawData.page,
        per_page: rawData.per_page,
        pages: rawData.pages,
      }
    : undefined;

  const typeIcon = (type: string) => {
    switch (type) {
      case "document":
        return (
          <svg
            width="14"
            height="14"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
          >
            <path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z" />
            <polyline points="14 2 14 8 20 8" />
          </svg>
        );
      case "video":
        return (
          <svg
            width="14"
            height="14"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
          >
            <polygon points="23 7 16 12 23 17 23 7" />
            <rect x="1" y="5" width="15" height="14" rx="2" />
          </svg>
        );
      case "image":
        return (
          <svg
            width="14"
            height="14"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
          >
            <rect x="3" y="3" width="18" height="18" rx="2" />
            <circle cx="8.5" cy="8.5" r="1.5" />
            <polyline points="21 15 16 10 5 21" />
          </svg>
        );
      default:
        return (
          <svg
            width="14"
            height="14"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
          >
            <path d="M13 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V9z" />
          </svg>
        );
    }
  };

  return (
    <div className="min-h-screen p-6 md:p-8">
      <div className="max-w-7xl mx-auto">
        {/* Header */}
        <div className="flex items-center justify-between mb-8">
          <div>
            <h1 className="text-2xl font-bold text-[var(--text-heading)]">
              Browse Archive
            </h1>
            <p className="text-sm text-[var(--text-secondary)] mt-1">
              {data ? `${data.total.toLocaleString()} records` : "Loading..."}
            </p>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={() => setViewMode("grid")}
              aria-label="Grid view"
              className={`p-2 rounded-lg transition-colors ${
                viewMode === "grid"
                  ? "bg-[var(--accent-teal-dim)] text-[var(--accent-teal)]"
                  : "text-[var(--text-dim)] hover:text-[var(--text-secondary)]"
              }`}
            >
              <svg
                width="18"
                height="18"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2"
              >
                <rect x="3" y="3" width="7" height="7" />
                <rect x="14" y="3" width="7" height="7" />
                <rect x="3" y="14" width="7" height="7" />
                <rect x="14" y="14" width="7" height="7" />
              </svg>
            </button>
            <button
              onClick={() => setViewMode("list")}
              aria-label="List view"
              className={`p-2 rounded-lg transition-colors ${
                viewMode === "list"
                  ? "bg-[var(--accent-teal-dim)] text-[var(--accent-teal)]"
                  : "text-[var(--text-dim)] hover:text-[var(--text-secondary)]"
              }`}
            >
              <svg
                width="18"
                height="18"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2"
              >
                <line x1="8" y1="6" x2="21" y2="6" />
                <line x1="8" y1="12" x2="21" y2="12" />
                <line x1="8" y1="18" x2="21" y2="18" />
                <line x1="3" y1="6" x2="3.01" y2="6" />
                <line x1="3" y1="12" x2="3.01" y2="12" />
                <line x1="3" y1="18" x2="3.01" y2="18" />
              </svg>
            </button>
          </div>
        </div>

        <div className="flex gap-6">
          {/* Filter sidebar */}
          <div className="hidden lg:block w-64 flex-shrink-0">
            <FilterPanel
              selectedTypes={selectedTypes}
              onTypesChange={setSelectedTypes}
              selectedClassifications={selectedClassifications}
              onClassificationsChange={setSelectedClassifications}
            />
          </div>

          {/* Main content */}
          <div className="flex-1">
            {isLoading && <SkeletonGrid count={6} />}

            {error && (
              <div className="glass-card-static p-8 text-center">
                <p className="text-[var(--text-secondary)]">
                  Unable to load documents. The API server may not be running
                  yet.
                </p>
                <p className="text-xs text-[var(--text-dim)] mt-2">
                  Start the backend at{" "}
                  {process.env.NEXT_PUBLIC_API_URL ||
                    "http://localhost:47143/api"}
                </p>
              </div>
            )}

            {data && data.items.length === 0 && (
              <div className="glass-card-static p-12 text-center">
                <div className="text-[var(--text-dim)] mb-3">
                  <svg
                    width="48"
                    height="48"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="1"
                    className="mx-auto"
                  >
                    <path d="M22 19a2 2 0 01-2 2H4a2 2 0 01-2-2V5a2 2 0 012-2h5l2 3h9a2 2 0 012 2z" />
                  </svg>
                </div>
                <p className="text-[var(--text-secondary)]">
                  No documents found matching your filters.
                </p>
              </div>
            )}

            {data && data.items.length > 0 && (
              <>
                {viewMode === "grid" ? (
                  <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
                    {items.map((item) => (
                      <GlassCard
                        key={item.id}
                        href={
                          item.type === "video"
                            ? `/video/${item.id}`
                            : `/doc/${item.id}`
                        }
                        className="p-5"
                      >
                        {item.type === "document" && (
                          <DocThumbnail
                            docId={item.id}
                            title={item.title}
                            onPreview={() =>
                              setLightbox({ id: item.id, title: item.title })
                            }
                            className="h-40 mb-4 -mt-1"
                          />
                        )}
                        {item.type === "video" && (
                          <DocThumbnail
                            docId={item.id}
                            title={item.title}
                            endpoint="videos"
                            className="h-40 mb-4 -mt-1"
                          />
                        )}
                        <div className="flex items-center gap-2 mb-3">
                          <SourceBadge source={item.source_slug} />
                          <span className="text-xs text-[var(--text-dim)]">
                            {item.date}
                          </span>
                        </div>
                        <h3 className="text-sm font-medium text-[var(--text-heading)] mb-2 line-clamp-2">
                          {item.title}
                        </h3>
                        {item.description && (
                          <p className="text-xs text-[var(--text-muted)] line-clamp-2 mb-3">
                            {item.description}
                          </p>
                        )}
                        <div className="flex items-center gap-3 text-xs text-[var(--text-dim)]">
                          <span className="flex items-center gap-1">
                            {typeIcon(item.type)}
                            {item.type}
                          </span>
                          {item.page_count && (
                            <span>{item.page_count} pages</span>
                          )}
                          {item.duration && (
                            <span>{Math.floor(item.duration / 60)}min</span>
                          )}
                        </div>
                      </GlassCard>
                    ))}
                  </div>
                ) : (
                  <div className="space-y-2">
                    {items.map((item) => (
                      <GlassCard
                        key={item.id}
                        href={
                          item.type === "video"
                            ? `/video/${item.id}`
                            : `/doc/${item.id}`
                        }
                        className="p-4 flex items-center gap-4"
                      >
                        {item.type === "document" ? (
                          <DocThumbnail
                            docId={item.id}
                            title={item.title}
                            onPreview={() =>
                              setLightbox({ id: item.id, title: item.title })
                            }
                            fallback={
                              <div className="text-[var(--text-dim)]">
                                {typeIcon(item.type)}
                              </div>
                            }
                            className="w-10 h-14 shrink-0"
                          />
                        ) : (
                          <div className="text-[var(--text-dim)]">
                            {typeIcon(item.type)}
                          </div>
                        )}
                        <div className="flex-1 min-w-0">
                          <h3 className="text-sm font-medium text-[var(--text-heading)] truncate">
                            {item.title}
                          </h3>
                          <div className="flex items-center gap-3 mt-1">
                            <SourceBadge source={item.source_slug} />
                            <span className="text-xs text-[var(--text-dim)]">
                              {item.date}
                            </span>
                            {item.page_count && (
                              <span className="text-xs text-[var(--text-dim)]">
                                {item.page_count}p
                              </span>
                            )}
                          </div>
                        </div>
                      </GlassCard>
                    ))}
                  </div>
                )}

                <Pagination
                  page={data.page}
                  totalPages={data.pages}
                  onPageChange={setPage}
                  className="mt-8"
                />
              </>
            )}
          </div>
        </div>
      </div>

      {lightbox && (
        <PdfLightbox
          docId={lightbox.id}
          title={lightbox.title}
          onClose={() => setLightbox(null)}
        />
      )}
    </div>
  );
}

export default function BrowsePage() {
  return (
    <Suspense
      fallback={
        <div className="min-h-screen p-8">
          <SkeletonGrid count={6} />
        </div>
      }
    >
      <BrowseContent />
    </Suspense>
  );
}
