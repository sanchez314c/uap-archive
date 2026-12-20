"use client";

import { useState } from "react";
import useSWR from "swr";
import { fetcher, apiUrl } from "@/lib/api";
import SourceBadge from "@/components/SourceBadge";
import Pagination from "@/components/Pagination";
import { SkeletonGrid } from "@/components/Skeleton";

interface VideoItem {
  id: string;
  filename: string;
  title: string;
  source_slug: string;
  date_estimated: string | null;
  duration_seconds: number;
  file_size_bytes: number;
  summary: string | null;
}

interface VideosResponse {
  total: number;
  page: number;
  per_page: number;
  pages: number;
  items: VideoItem[];
}

function formatDuration(seconds: number): string {
  const m = Math.floor(seconds / 60);
  const s = seconds % 60;
  return `${m}:${s.toString().padStart(2, "0")}`;
}

function formatSize(bytes: number): string {
  if (bytes > 1e9) return `${(bytes / 1e9).toFixed(1)} GB`;
  if (bytes > 1e6) return `${(bytes / 1e6).toFixed(0)} MB`;
  return `${(bytes / 1e3).toFixed(0)} KB`;
}

export default function VideosPage() {
  const [page, setPage] = useState(1);
  const [activeVideo, setActiveVideo] = useState<string | null>(null);
  const { data, error, isLoading } = useSWR<VideosResponse>(
    apiUrl("videos", { page, per_page: 18 }),
    fetcher,
  );

  const videos = data?.items || [];
  const apiBase =
    process.env.NEXT_PUBLIC_API_URL || "http://localhost:47143/api";

  return (
    <div className="min-h-screen p-6 md:p-8">
      <div className="max-w-7xl mx-auto">
        <div className="mb-8">
          <h1 className="text-2xl font-bold text-[var(--text-heading)]">
            Videos
          </h1>
          <p className="text-sm text-[var(--text-secondary)] mt-1">
            {data ? `${data.total} declassified UAP videos` : "Loading..."}
          </p>
        </div>

        {isLoading && <SkeletonGrid count={6} />}

        {error && (
          <div className="glass-card-static p-8 text-center">
            <p className="text-[var(--text-secondary)]">
              Unable to load videos.
            </p>
            <p className="text-xs text-[var(--text-dim)] mt-2">
              The API server may not be running.
            </p>
          </div>
        )}

        {data && videos.length > 0 && (
          <>
            <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-5">
              {videos.map((video) => (
                <div
                  key={video.id}
                  className="glass-card rounded-xl overflow-hidden"
                >
                  {activeVideo === video.id ? (
                    <div className="relative aspect-video bg-black">
                      <video
                        className="w-full h-full"
                        controls
                        autoPlay
                        src={`${apiBase}/videos/${video.id}/stream`}
                      />
                      <button
                        onClick={() => setActiveVideo(null)}
                        aria-label="Close video player"
                        className="absolute top-2 right-2 p-1.5 rounded-lg bg-black/70 text-white hover:bg-black/90 transition-colors"
                      >
                        <svg
                          width="14"
                          height="14"
                          viewBox="0 0 24 24"
                          fill="none"
                          stroke="currentColor"
                          strokeWidth="2"
                        >
                          <line x1="18" y1="6" x2="6" y2="18" />
                          <line x1="6" y1="6" x2="18" y2="18" />
                        </svg>
                      </button>
                    </div>
                  ) : (
                    <button
                      onClick={() => setActiveVideo(video.id)}
                      className="relative aspect-video w-full bg-black flex items-center justify-center group cursor-pointer overflow-hidden"
                    >
                      <img
                        src={`${apiBase}/videos/${video.id}/thumbnail`}
                        alt={video.title}
                        className="absolute inset-0 w-full h-full object-cover opacity-80 group-hover:opacity-100 group-hover:scale-105 transition-all duration-300"
                        onError={(e) => {
                          (e.target as HTMLImageElement).style.display = "none";
                        }}
                      />
                      <div className="absolute inset-0 bg-gradient-to-t from-black/60 to-transparent" />
                      <div className="w-16 h-16 rounded-full bg-[var(--accent-teal)]/20 border border-[var(--accent-teal)]/40 flex items-center justify-center group-hover:scale-110 group-hover:bg-[var(--accent-teal)]/30 transition-all">
                        <svg
                          width="24"
                          height="24"
                          viewBox="0 0 24 24"
                          fill="var(--accent-teal)"
                          stroke="none"
                        >
                          <polygon points="5 3 19 12 5 21 5 3" />
                        </svg>
                      </div>
                      <div className="absolute bottom-3 right-3 px-2 py-0.5 rounded bg-black/70 text-xs text-white font-mono">
                        {formatDuration(video.duration_seconds)}
                      </div>
                    </button>
                  )}

                  <div className="p-4">
                    <div className="flex items-center gap-2 mb-2">
                      <SourceBadge source={video.source_slug} />
                      {video.date_estimated && (
                        <span className="text-xs text-[var(--text-dim)]">
                          {video.date_estimated}
                        </span>
                      )}
                    </div>
                    <h3 className="text-sm font-medium text-[var(--text-heading)] mb-1 line-clamp-2">
                      {video.title}
                    </h3>
                    {video.summary && (
                      <p className="text-xs text-[var(--text-muted)] line-clamp-2 mb-2">
                        {video.summary}
                      </p>
                    )}
                    <div className="flex items-center gap-3 text-xs text-[var(--text-dim)]">
                      <span>{formatDuration(video.duration_seconds)}</span>
                      <span>{formatSize(video.file_size_bytes)}</span>
                    </div>
                  </div>
                </div>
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

        {data && videos.length === 0 && (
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
                <polygon points="23 7 16 12 23 17 23 7" />
                <rect x="1" y="5" width="15" height="14" rx="2" />
              </svg>
            </div>
            <p className="text-[var(--text-secondary)]">
              No videos available yet.
            </p>
            <p className="text-xs text-[var(--text-dim)] mt-1">
              Declassified UAP videos will appear here once ingested.
            </p>
          </div>
        )}
      </div>
    </div>
  );
}
