"use client";

import { useState } from "react";
import useSWR from "swr";
import { fetcher, getAssets, apiUrl } from "@/lib/api";
import SourceBadge from "@/components/SourceBadge";
import Pagination from "@/components/Pagination";
import { SkeletonGrid } from "@/components/Skeleton";

interface ImageItem {
  id: string;
  filename: string;
  title: string | null;
  source_slug: string;
  date_estimated: string | null;
  file_size_bytes: number;
  summary: string | null;
}

interface BrowseResponse {
  total: number;
  page: number;
  per_page: number;
  pages: number;
  items: ImageItem[];
}

interface NaraEntry {
  id: string;
  zip_path: string;
  entry_path: string;
  compressed_size: number | null;
  uncompressed_size: number | null;
  file_type: string | null;
  nara_series: string | null;
}

interface NaraResponse {
  items: NaraEntry[];
  total: number;
  page: number;
  per_page: number;
  pages: number;
}

type ViewMode = "standalone" | "nara";

function cleanFilename(filename: string): string {
  return filename
    .replace(/\.[^.]+$/, "")
    .replace(/[-_]+/g, " ")
    .replace(/([a-z])([A-Z])/g, "$1 $2")
    .replace(/\b\w/g, (c) => c.toUpperCase())
    .slice(0, 80);
}

export default function ImagesPage() {
  const [viewMode, setViewMode] = useState<ViewMode>("standalone");
  const [page, setPage] = useState(1);
  const [naraPage, setNaraPage] = useState(1);
  const [lightboxSrc, setLightboxSrc] = useState<string | null>(null);
  const [lightboxTitle, setLightboxTitle] = useState<string>("");

  const { data, error, isLoading } = useSWR<BrowseResponse>(
    getAssets(page, 60, { asset_type: "image" }),
    fetcher,
  );

  const {
    data: naraData,
    error: naraError,
    isLoading: naraLoading,
  } = useSWR<NaraResponse>(
    viewMode === "nara"
      ? apiUrl("nara/images", { page: naraPage, per_page: 60 })
      : null,
    fetcher,
  );

  const apiBase =
    process.env.NEXT_PUBLIC_API_URL || "http://localhost:47143/api";
  const items = data?.items || [];
  const naraItems = naraData?.items || [];

  const openLightbox = (src: string, title: string) => {
    setLightboxSrc(src);
    setLightboxTitle(title);
  };

  return (
    <div className="min-h-screen p-6 md:p-8">
      <div className="max-w-7xl mx-auto">
        <div className="flex items-center justify-between mb-8">
          <div>
            <h1 className="text-2xl font-bold text-[var(--text-heading)]">
              Images
            </h1>
            <p className="text-sm text-[var(--text-secondary)] mt-1">
              {viewMode === "standalone"
                ? data
                  ? `${data.total} standalone images`
                  : "Loading..."
                : naraData
                  ? `${naraData.total.toLocaleString()} NARA archive images`
                  : "Loading..."}
            </p>
          </div>
          <div className="flex gap-2">
            <button
              onClick={() => {
                setViewMode("standalone");
                setPage(1);
              }}
              className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-colors ${
                viewMode === "standalone"
                  ? "bg-[var(--accent-teal-dim)] text-[var(--accent-teal)]"
                  : "text-[var(--text-dim)] hover:text-[var(--text-secondary)]"
              }`}
            >
              Standalone ({data?.total || 0})
            </button>
            <button
              onClick={() => {
                setViewMode("nara");
                setNaraPage(1);
              }}
              className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-colors ${
                viewMode === "nara"
                  ? "bg-[var(--accent-teal-dim)] text-[var(--accent-teal)]"
                  : "text-[var(--text-dim)] hover:text-[var(--text-secondary)]"
              }`}
            >
              NARA Archive (82,878)
            </button>
          </div>
        </div>

        {viewMode === "standalone" && (
          <>
            {isLoading && <SkeletonGrid count={8} />}
            {error && (
              <div className="glass-card-static p-8 text-center">
                <p className="text-[var(--text-secondary)]">
                  Unable to load images.
                </p>
                <p className="text-xs text-[var(--text-dim)] mt-2">
                  The API server may not be running.
                </p>
              </div>
            )}
            {!isLoading && !error && items.length === 0 && (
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
                    <rect x="3" y="3" width="18" height="18" rx="2" />
                    <circle cx="8.5" cy="8.5" r="1.5" />
                    <polyline points="21 15 16 10 5 21" />
                  </svg>
                </div>
                <p className="text-[var(--text-secondary)]">
                  No standalone images found.
                </p>
                <p className="text-xs text-[var(--text-dim)] mt-1">
                  Try the NARA Archive tab for 82,878+ historical images.
                </p>
              </div>
            )}
            {items.length > 0 && (
              <>
                <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-4 gap-4">
                  {items.map((img) => (
                    <button
                      key={img.id}
                      onClick={() =>
                        openLightbox(
                          `${apiBase}/docs/${img.id}/thumbnail`,
                          img.title || cleanFilename(img.filename),
                        )
                      }
                      className="glass-card rounded-xl overflow-hidden group cursor-pointer text-left"
                    >
                      <div className="aspect-square bg-[var(--glass-bg)] flex items-center justify-center relative overflow-hidden">
                        <img
                          src={`${apiBase}/docs/${img.id}/thumbnail`}
                          alt={img.title || cleanFilename(img.filename)}
                          className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-300"
                          loading="lazy"
                          onError={(e) => {
                            const el = e.target as HTMLImageElement;
                            el.style.display = "none";
                            el.parentElement
                              ?.querySelector(".fallback-icon")
                              ?.classList.remove("hidden");
                          }}
                        />
                        <div className="fallback-icon hidden absolute inset-0 flex items-center justify-center">
                          <svg
                            width="48"
                            height="48"
                            viewBox="0 0 24 24"
                            fill="none"
                            stroke="var(--text-dim)"
                            strokeWidth="1"
                          >
                            <rect x="3" y="3" width="18" height="18" rx="2" />
                            <circle cx="8.5" cy="8.5" r="1.5" />
                            <polyline points="21 15 16 10 5 21" />
                          </svg>
                        </div>
                      </div>
                      <div className="p-3">
                        <SourceBadge source={img.source_slug} />
                        <h3 className="text-xs font-medium text-[var(--text-heading)] line-clamp-2 mt-1">
                          {img.title || cleanFilename(img.filename)}
                        </h3>
                      </div>
                    </button>
                  ))}
                </div>
                {data && data.pages > 1 && (
                  <Pagination
                    page={data.page}
                    totalPages={data.pages}
                    onPageChange={setPage}
                    className="mt-8"
                  />
                )}
              </>
            )}
          </>
        )}

        {viewMode === "nara" && (
          <>
            {naraLoading && <SkeletonGrid count={8} />}
            {naraError && (
              <div className="glass-card-static p-8 text-center">
                <p className="text-[var(--text-secondary)]">
                  Unable to load NARA images.
                </p>
                <p className="text-xs text-[var(--text-dim)] mt-2">
                  The NARA extraction API may not be available.
                </p>
              </div>
            )}
            {!naraLoading && !naraError && naraItems.length === 0 && (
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
                    <rect x="3" y="3" width="18" height="18" rx="2" />
                    <circle cx="8.5" cy="8.5" r="1.5" />
                    <polyline points="21 15 16 10 5 21" />
                  </svg>
                </div>
                <p className="text-[var(--text-secondary)]">
                  No NARA archive images found.
                </p>
              </div>
            )}
            {naraItems.length > 0 && (
              <>
                <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-4 gap-4">
                  {naraItems.map((entry) => (
                    <button
                      key={entry.id}
                      onClick={() =>
                        openLightbox(
                          `${apiBase}/nara/extract/${entry.id}`,
                          cleanFilename(entry.entry_path),
                        )
                      }
                      className="glass-card rounded-xl overflow-hidden group cursor-pointer text-left"
                    >
                      <div className="aspect-square bg-[var(--glass-bg)] flex items-center justify-center relative overflow-hidden">
                        <img
                          src={`${apiBase}/nara/extract/${entry.id}`}
                          alt={cleanFilename(entry.entry_path)}
                          className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-300"
                          loading="lazy"
                          onError={(e) => {
                            const el = e.target as HTMLImageElement;
                            el.style.display = "none";
                            el.parentElement
                              ?.querySelector(".fallback-icon")
                              ?.classList.remove("hidden");
                          }}
                        />
                        <div className="fallback-icon hidden absolute inset-0 flex items-center justify-center">
                          <svg
                            width="48"
                            height="48"
                            viewBox="0 0 24 24"
                            fill="none"
                            stroke="var(--text-dim)"
                            strokeWidth="1"
                          >
                            <rect x="3" y="3" width="18" height="18" rx="2" />
                            <circle cx="8.5" cy="8.5" r="1.5" />
                            <polyline points="21 15 16 10 5 21" />
                          </svg>
                        </div>
                      </div>
                      <div className="p-3">
                        <span className="text-[10px] px-1.5 py-0.5 rounded bg-[rgba(20,184,166,0.1)] text-[var(--accent-teal)]">
                          NARA
                        </span>
                        <h3 className="text-xs font-medium text-[var(--text-heading)] line-clamp-2 mt-1">
                          {cleanFilename(entry.entry_path)}
                        </h3>
                        {entry.uncompressed_size && (
                          <span className="text-[10px] text-[var(--text-dim)]">
                            {(entry.uncompressed_size / 1048576).toFixed(1)} MB
                          </span>
                        )}
                      </div>
                    </button>
                  ))}
                </div>
                {naraData && naraData.pages > 1 && (
                  <Pagination
                    page={naraData.page}
                    totalPages={naraData.pages}
                    onPageChange={setNaraPage}
                    className="mt-8"
                  />
                )}
              </>
            )}
          </>
        )}
      </div>

      {lightboxSrc && (
        <div
          className="fixed inset-0 z-50 bg-black/90 flex items-center justify-center p-4"
          onClick={() => setLightboxSrc(null)}
        >
          <button
            onClick={() => setLightboxSrc(null)}
            aria-label="Close lightbox"
            className="absolute top-4 right-4 p-2 rounded-lg bg-white/10 text-white hover:bg-white/20 transition-colors z-10"
          >
            <svg
              width="20"
              height="20"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
            >
              <line x1="18" y1="6" x2="6" y2="18" />
              <line x1="6" y1="6" x2="18" y2="18" />
            </svg>
          </button>
          <div
            className="max-w-4xl max-h-[85vh] flex flex-col items-center"
            onClick={(e) => e.stopPropagation()}
          >
            <img
              src={lightboxSrc}
              alt={lightboxTitle}
              className="max-w-full max-h-[70vh] object-contain rounded-lg"
            />
            <div className="mt-4 text-center">
              <h3 className="text-sm font-medium text-white">
                {lightboxTitle}
              </h3>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
