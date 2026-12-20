"use client";

import { use, useRef, useState } from "react";
import useSWR from "swr";
import { getVideo, fetcher } from "@/lib/api";
import type { Video } from "@/lib/types";
import SourceBadge from "@/components/SourceBadge";
import { SkeletonCard } from "@/components/Skeleton";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:47143/api";

function formatTime(seconds: number): string {
  const m = Math.floor(seconds / 60);
  const s = Math.floor(seconds % 60);
  return `${m}:${s.toString().padStart(2, "0")}`;
}

function formatTimeMs(ms: number): string {
  return formatTime(ms / 1000);
}

export default function VideoPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = use(params);
  const videoRef = useRef<HTMLVideoElement>(null);
  const [activeSegment, setActiveSegment] = useState(-1);
  const {
    data: video,
    error,
    isLoading,
  } = useSWR<Video>(getVideo(id), fetcher);

  const seekTo = (timeMs: number) => {
    if (videoRef.current) {
      videoRef.current.currentTime = timeMs / 1000;
      videoRef.current.play();
    }
  };

  if (isLoading) {
    return (
      <div className="min-h-screen p-6 md:p-8">
        <div className="max-w-7xl mx-auto">
          <div className="skeleton h-8 w-1/2 mb-4" />
          <div className="skeleton h-[400px] w-full rounded-xl mb-6" />
          <SkeletonCard />
        </div>
      </div>
    );
  }

  if (error || !video) {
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
                <polygon points="23 7 16 12 23 17 23 7" />
                <rect x="1" y="5" width="15" height="14" rx="2" />
              </svg>
            </div>
            <h2 className="text-lg text-[var(--text-heading)] mb-2">
              Video Not Found
            </h2>
            <p className="text-sm text-[var(--text-secondary)]">
              This video may not exist or the API server is not running.
            </p>
            <p className="text-xs text-[var(--text-dim)] mt-2">
              Video ID: {id}
            </p>
          </div>
        </div>
      </div>
    );
  }

  const streamUrl = `${API_URL}/videos/${video.id}/stream`;
  const thumbnailUrl = `${API_URL}/videos/${video.id}/thumbnail`;
  const resolution =
    video.width && video.height ? `${video.width}x${video.height}` : null;
  const durationSeconds = video.duration_seconds || 0;

  return (
    <div className="min-h-screen p-6 md:p-8">
      <div className="max-w-7xl mx-auto">
        {/* Header */}
        <div className="flex items-center gap-3 mb-6">
          <h1 className="text-xl font-bold text-[var(--text-heading)]">
            {video.title || video.filename}
          </h1>
          {video.source_slug && (
            <SourceBadge source={video.source_slug} size="md" />
          )}
        </div>

        <div className="flex gap-6">
          {/* Main column */}
          <div className="flex-1">
            {/* Video player */}
            <div className="glass-card-static overflow-hidden mb-6">
              <video
                ref={videoRef}
                controls
                className="w-full aspect-video bg-black"
                poster={thumbnailUrl}
                onTimeUpdate={(e) => {
                  const t = e.currentTarget.currentTime;
                  if (video.transcript && video.transcript.length > 0) {
                    const tMs = t * 1000;
                    const idx = video.transcript.findIndex(
                      (seg) => tMs >= seg.start_ms && tMs < seg.end_ms,
                    );
                    if (idx !== activeSegment) setActiveSegment(idx);
                  }
                }}
              >
                <source src={streamUrl} type="video/mp4" />
                Your browser does not support the video element.
              </video>
            </div>

            {/* Transcript */}
            {video.transcript && video.transcript.length > 0 && (
              <div className="glass-card-static p-5">
                <h3 className="text-xs uppercase tracking-wider text-[var(--text-dim)] mb-4 font-medium">
                  Transcript
                </h3>
                <div className="space-y-1 max-h-[400px] overflow-y-auto">
                  {video.transcript.map((seg, i) => (
                    <button
                      key={seg.id || i}
                      onClick={() => seekTo(seg.start_ms)}
                      className={`w-full text-left px-3 py-2 rounded-lg text-sm transition-colors flex gap-3 ${
                        i === activeSegment
                          ? "bg-[var(--accent-teal-dim)] text-[var(--accent-teal)]"
                          : "text-[var(--text-secondary)] hover:bg-[var(--glass-bg)] hover:text-[var(--text-primary)]"
                      }`}
                    >
                      <span className="text-xs text-[var(--text-dim)] font-mono w-10 flex-shrink-0 pt-0.5">
                        {formatTimeMs(seg.start_ms)}
                      </span>
                      <span className="flex-1">{seg.text}</span>
                    </button>
                  ))}
                </div>
              </div>
            )}

            {(!video.transcript || video.transcript.length === 0) && (
              <div className="glass-card-static p-8 text-center">
                <p className="text-sm text-[var(--text-muted)]">
                  No transcript available for this video.
                </p>
              </div>
            )}
          </div>

          {/* Right sidebar */}
          <div className="w-72 hidden lg:block flex-shrink-0 space-y-4">
            {/* Metadata */}
            <div className="glass-card-static p-5">
              <h3 className="text-xs uppercase tracking-wider text-[var(--text-dim)] mb-4 font-medium">
                Video Details
              </h3>
              <div className="space-y-3">
                <div>
                  <div className="text-[10px] uppercase tracking-wider text-[var(--text-dim)]">
                    Duration
                  </div>
                  <div className="text-sm text-[var(--text-primary)] mt-0.5">
                    {formatTime(durationSeconds)}
                  </div>
                </div>
                {resolution && (
                  <div>
                    <div className="text-[10px] uppercase tracking-wider text-[var(--text-dim)]">
                      Resolution
                    </div>
                    <div className="text-sm text-[var(--text-primary)] mt-0.5">
                      {resolution}
                    </div>
                  </div>
                )}
                {video.source_slug && (
                  <div>
                    <div className="text-[10px] uppercase tracking-wider text-[var(--text-dim)]">
                      Source
                    </div>
                    <div className="text-sm text-[var(--text-primary)] mt-0.5">
                      {video.source_slug}
                    </div>
                  </div>
                )}
                {video.date_estimated && (
                  <div>
                    <div className="text-[10px] uppercase tracking-wider text-[var(--text-dim)]">
                      Date
                    </div>
                    <div className="text-sm text-[var(--text-primary)] mt-0.5">
                      {video.date_estimated}
                    </div>
                  </div>
                )}
              </div>
            </div>

            {/* Description */}
            {video.summary && (
              <div className="glass-card-static p-5">
                <h3 className="text-xs uppercase tracking-wider text-[var(--text-dim)] mb-3 font-medium">
                  Description
                </h3>
                <p className="text-sm text-[var(--text-secondary)] leading-relaxed">
                  {video.summary}
                </p>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
