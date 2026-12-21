"use client";

import { useEffect } from "react";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:47143/api";

interface PdfLightboxProps {
  docId: string;
  title: string;
  onClose: () => void;
}

/** Full-screen glass modal that previews a PDF without leaving the page. */
export default function PdfLightbox({ docId, title, onClose }: PdfLightboxProps) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    document.addEventListener("keydown", onKey);
    document.body.style.overflow = "hidden";
    return () => {
      document.removeEventListener("keydown", onKey);
      document.body.style.overflow = "";
    };
  }, [onClose]);

  const pdfUrl = `${API_URL}/docs/${docId}/pdf`;

  return (
    <div
      className="fixed inset-0 z-[2000] flex items-center justify-center p-4 md:p-8"
      role="dialog"
      aria-modal="true"
      aria-label={`Preview: ${title}`}
    >
      {/* Backdrop */}
      <div
        className="absolute inset-0 bg-black/80 backdrop-blur-sm"
        onClick={onClose}
      />

      {/* Panel */}
      <div className="relative w-full max-w-5xl h-full max-h-[92vh] glass-card-static flex flex-col overflow-hidden">
        {/* Title bar */}
        <div className="flex items-center gap-3 px-4 py-3 border-b border-[var(--glass-border)] shrink-0">
          <svg
            width="15"
            height="15"
            viewBox="0 0 24 24"
            fill="none"
            stroke="var(--accent-teal)"
            strokeWidth="2"
            className="shrink-0"
          >
            <path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z" />
            <polyline points="14 2 14 8 20 8" />
          </svg>
          <span className="text-sm font-medium text-[var(--text-heading)] truncate flex-1">
            {title}
          </span>
          <a
            href={`/doc/${docId}`}
            className="text-xs px-3 py-1.5 rounded-lg bg-[var(--accent-teal-dim)] text-[var(--accent-teal)] hover:bg-[var(--accent-teal)] hover:text-white transition-colors whitespace-nowrap"
          >
            Full view
          </a>
          <a
            href={pdfUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="text-xs px-3 py-1.5 rounded-lg bg-[var(--glass-bg)] border border-[var(--glass-border)] text-[var(--text-secondary)] hover:text-[var(--accent-teal)] hover:border-[var(--accent-teal)] transition-colors whitespace-nowrap"
          >
            Download
          </a>
          <button
            onClick={onClose}
            aria-label="Close preview"
            className="p-1.5 rounded-lg text-[var(--text-dim)] hover:text-[var(--text-primary)] hover:bg-[var(--glass-bg)] transition-colors"
          >
            <svg
              width="16"
              height="16"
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

        {/* PDF */}
        <iframe src={pdfUrl} title={title} className="w-full flex-1 bg-[#1a1b1f]" />
      </div>
    </div>
  );
}
