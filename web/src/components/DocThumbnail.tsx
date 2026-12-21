"use client";

import { useState } from "react";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:47143/api";

interface DocThumbnailProps {
  docId: string;
  title: string;
  /** Fired when the user clicks the thumbnail (opens the lightbox). */
  onPreview?: () => void;
  /** Rendered instead when no thumbnail exists (404). */
  fallback?: React.ReactNode;
  /** API namespace serving the thumbnail. */
  endpoint?: "docs" | "videos";
  className?: string;
}

/** First-page PDF thumbnail with hover zoom affordance. Renders the
 *  fallback (or nothing) when no thumbnail exists so cards degrade clean. */
export default function DocThumbnail({
  docId,
  title,
  onPreview,
  fallback = null,
  endpoint = "docs",
  className = "",
}: DocThumbnailProps) {
  const [failed, setFailed] = useState(false);
  if (failed) return <>{fallback}</>;

  return (
    <div
      role={onPreview ? "button" : undefined}
      tabIndex={onPreview ? 0 : undefined}
      aria-label={onPreview ? `Preview ${title}` : undefined}
      onClick={(e) => {
        if (!onPreview) return;
        e.preventDefault();
        e.stopPropagation();
        onPreview();
      }}
      onKeyDown={(e) => {
        if (!onPreview) return;
        if (e.key === "Enter" || e.key === " ") {
          e.preventDefault();
          e.stopPropagation();
          onPreview();
        }
      }}
      className={`relative group/thumb overflow-hidden rounded-lg border border-[var(--glass-border)] bg-[var(--bg-surface)] ${onPreview ? "cursor-zoom-in" : ""} ${className}`}
    >
      {/* eslint-disable-next-line @next/next/no-img-element -- API-served, dynamic origin */}
      <img
        src={`${API_URL}/${endpoint}/${docId}/thumbnail`}
        alt={`First page of ${title}`}
        loading="lazy"
        onError={() => setFailed(true)}
        className="w-full h-full object-cover object-top"
      />
      {onPreview && (
        <div className="absolute inset-0 flex items-center justify-center bg-black/0 group-hover/thumb:bg-black/40 transition-colors">
          <div className="opacity-0 group-hover/thumb:opacity-100 transition-opacity p-2 rounded-full bg-[var(--accent-teal)]/90">
            <svg
              width="16"
              height="16"
              viewBox="0 0 24 24"
              fill="none"
              stroke="#fff"
              strokeWidth="2"
            >
              <circle cx="11" cy="11" r="8" />
              <path d="M21 21l-4.35-4.35" />
              <line x1="11" y1="8" x2="11" y2="14" />
              <line x1="8" y1="11" x2="14" y2="11" />
            </svg>
          </div>
        </div>
      )}
    </div>
  );
}
