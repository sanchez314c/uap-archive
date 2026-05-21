'use client';

import { use, useRef, useState } from 'react';
import useSWR from 'swr';
import { getVideo, fetcher } from '@/lib/api';
import type { Video } from '@/lib/types';
import GlassCard from '@/components/GlassCard';
import SourceBadge from '@/components/SourceBadge';
import { SkeletonCard, SkeletonLine } from '@/components/Skeleton';

function formatTime(seconds: number): string {
  const m = Math.floor(seconds / 60);
  const s = Math.floor(seconds % 60);
  return `${m}:${s.toString().padStart(2, '0')}`;
}

export default function VideoPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const videoRef = useRef<HTMLVideoElement>(null);
  const [activeSegment, setActiveSegment] = useState(-1);
  const { data: video, error, isLoading } = useSWR<Video>(getVideo(id), fetcher);

  const seekTo = (time: number) => {
    if (videoRef.current) {
      videoRef.current.currentTime = time;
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
              <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1" className="mx-auto">
                <polygon points="23 7 16 12 23 17 23 7" />
                <rect x="1" y="5" width="15" height="14" rx="2" />
              </svg>
            </div>
            <h2 className="text-lg text-[var(--text-heading)] mb-2">Video Not Found</h2>
            <p className="text-sm text-[var(--text-secondary)]">
              This video may not exist or the API server is not running.
            </p>
            <p className="text-xs text-[var(--text-dim)] mt-2">Video ID: {id}</p>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen p-6 md:p-8">
      <div className="max-w-7xl mx-auto">
        {/* Header */}
        <div className="flex items-center gap-3 mb-6">
          <h1 className="text-xl font-bold text-[var(--text-heading)]">{video.title}</h1>
          <SourceBadge source={video.source_slug} size="md" />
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
                poster={video.poster_url || undefined}
                onTimeUpdate={(e) => {
                  const t = e.currentTarget.currentTime;
                  if (video.transcript) {
                    const idx = video.transcript.findIndex(
                      (seg) => t >= seg.start && t < seg.end
                    );
                    if (idx !== activeSegment) setActiveSegment(idx);
                  }
                }}
              >
                <source src={video.file_url} type="video/mp4" />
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
                      key={i}
                      onClick={() => seekTo(seg.start)}
                      className={`w-full text-left px-3 py-2 rounded-lg text-sm transition-colors flex gap-3 ${
                        i === activeSegment
                          ? 'bg-[var(--accent-teal-dim)] text-[var(--accent-teal)]'
                          : 'text-[var(--text-secondary)] hover:bg-[var(--glass-bg)] hover:text-[var(--text-primary)]'
                      }`}
                    >
                      <span className="text-xs text-[var(--text-dim)] font-mono w-10 flex-shrink-0 pt-0.5">
                        {formatTime(seg.start)}
                      </span>
                      <span className="flex-1">
                        {seg.speaker && (
                          <span className="font-medium text-[var(--text-heading)] mr-1">
                            {seg.speaker}:
                          </span>
                        )}
                        {seg.text}
                      </span>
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
                  <div className="text-[10px] uppercase tracking-wider text-[var(--text-dim)]">Duration</div>
                  <div className="text-sm text-[var(--text-primary)] mt-0.5">{formatTime(video.duration)}</div>
                </div>
                {video.resolution && (
                  <div>
                    <div className="text-[10px] uppercase tracking-wider text-[var(--text-dim)]">Resolution</div>
                    <div className="text-sm text-[var(--text-primary)] mt-0.5">{video.resolution}</div>
                  </div>
                )}
                <div>
                  <div className="text-[10px] uppercase tracking-wider text-[var(--text-dim)]">Source</div>
                  <div className="text-sm text-[var(--text-primary)] mt-0.5">{video.source}</div>
                </div>
                {video.date && (
                  <div>
                    <div className="text-[10px] uppercase tracking-wider text-[var(--text-dim)]">Date</div>
                    <div className="text-sm text-[var(--text-primary)] mt-0.5">{video.date}</div>
                  </div>
                )}
              </div>
            </div>

            {/* Description */}
            {video.description && (
              <div className="glass-card-static p-5">
                <h3 className="text-xs uppercase tracking-wider text-[var(--text-dim)] mb-3 font-medium">
                  Description
                </h3>
                <p className="text-sm text-[var(--text-secondary)] leading-relaxed">
                  {video.description}
                </p>
              </div>
            )}

            {/* Related videos */}
            {video.related_video_ids.length > 0 && (
              <div className="glass-card-static p-5">
                <h3 className="text-xs uppercase tracking-wider text-[var(--text-dim)] mb-3 font-medium">
                  Related Videos
                </h3>
                <div className="space-y-2">
                  {video.related_video_ids.map((vid) => (
                    <a
                      key={vid}
                      href={`/video/${vid}`}
                      className="block text-sm text-[var(--text-secondary)] hover:text-[var(--accent-teal)] transition-colors truncate"
                    >
                      {vid}
                    </a>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
