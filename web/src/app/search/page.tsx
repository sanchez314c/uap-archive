"use client";

import { useState, useRef, useEffect, useCallback, Suspense } from "react";
import { useSearchParams } from "next/navigation";
import useSWR from "swr";
import { fetcher } from "@/lib/api";
import SearchBar from "@/components/SearchBar";
import GlassCard from "@/components/GlassCard";
import SourceBadge from "@/components/SourceBadge";
import { SkeletonCard } from "@/components/Skeleton";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:47143/api";

interface SearchResult {
  chunk_id: string | null;
  asset_id: string;
  asset_title: string | null;
  asset_type: string;
  source_slug: string;
  page_number: number | null;
  text: string;
  rank: number;
  score: number;
}

interface SearchResponse {
  results: SearchResult[];
  total: number;
  mode: string;
  query: string;
}

interface AiSource {
  title: string;
  source: string;
  score: number;
  asset_id?: string;
  page?: number | null;
}

interface MethodologyQuery {
  sql: string;
  row_count?: number | null;
  error?: string | null;
}

function isGarbled(text: string): boolean {
  if (!text) return true;
  const alpha = text.replace(/[^a-zA-Z]/g, "").length;
  if (alpha / text.length < 0.35) return true;
  if (/endstream|endobj|\/Type\//.test(text)) return true;
  return false;
}

function dedup(results: SearchResult[]): SearchResult[] {
  const seen = new Set<string>();
  return results.filter((r) => {
    const key = `${r.asset_title || ""}::${r.page_number ?? ""}`;
    if (seen.has(key)) return false;
    seen.add(key);
    return true;
  });
}

interface DocGroup {
  asset_id: string;
  asset_title: string | null;
  source_slug: string;
  best: number;
  hits: SearchResult[];
  totalHits: number;
}

/** Collapse chunk-level results into one card per document. */
function groupByDocument(results: SearchResult[]): DocGroup[] {
  const groups = new Map<string, DocGroup>();
  for (const r of results) {
    const score = r.rank || r.score || 0;
    const g = groups.get(r.asset_id);
    if (!g) {
      groups.set(r.asset_id, {
        asset_id: r.asset_id,
        asset_title: r.asset_title,
        source_slug: r.source_slug,
        best: score,
        hits: [r],
        totalHits: 1,
      });
    } else {
      g.totalHits += 1;
      g.best = Math.max(g.best, score);
      if (g.hits.length < 3) g.hits.push(r);
    }
  }
  return Array.from(groups.values()).sort((a, b) => b.best - a.best);
}

function docHref(assetId: string, page: number | null | undefined): string {
  return page != null ? `/doc/${assetId}?page=${page}` : `/doc/${assetId}`;
}

const SEARCH_MODES = [
  { value: "hybrid", label: "Hybrid" },
  { value: "literal", label: "Keyword" },
  { value: "semantic", label: "Semantic" },
] as const;

function SearchContent() {
  const params = useSearchParams();
  const initialQ = params.get("q") || "";
  const [query, setQuery] = useState(initialQ);
  const [submitted, setSubmitted] = useState(initialQ);
  const [mode, setMode] = useState<string>("hybrid");

  // AI streaming state
  const [aiStreaming, setAiStreaming] = useState(false);
  const [aiProgress, setAiProgress] = useState(0);
  const [aiPhase, setAiPhase] = useState("");
  const [aiAnswer, setAiAnswer] = useState("");
  const [aiSources, setAiSources] = useState<AiSource[]>([]);
  const [aiQueries, setAiQueries] = useState<MethodologyQuery[]>([]);
  const [aiError, setAiError] = useState("");
  const [aiCollapsed, setAiCollapsed] = useState(false);
  const abortRef = useRef<AbortController | null>(null);

  // Document search via useSWR (mode selectable: hybrid/literal/semantic)
  const searchUrl = submitted
    ? `${API_URL}/search?${new URLSearchParams({ q: submitted, mode, limit: "30" })}`
    : null;

  const { data: rawResults, isLoading: searchLoading } = useSWR<SearchResponse>(
    searchUrl,
    fetcher,
  );

  const docGroups = rawResults
    ? groupByDocument(
        dedup(rawResults.results).filter((r) => !isGarbled(r.text)),
      )
    : [];

  // SSE stream for AI answer
  const streamAI = useCallback(async (q: string) => {
    if (abortRef.current) abortRef.current.abort();
    const controller = new AbortController();
    abortRef.current = controller;

    setAiStreaming(true);
    setAiProgress(5);
    setAiPhase("Connecting...");
    setAiAnswer("");
    setAiSources([]);
    setAiQueries([]);
    setAiError("");
    setAiCollapsed(false);

    try {
      const res = await fetch(`${API_URL}/ask`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: q }),
        signal: controller.signal,
      });

      if (!res.ok) throw new Error(`API error: ${res.status}`);
      if (!res.body) throw new Error("No stream body");

      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split("\n");
        buffer = lines.pop() || "";

        for (const line of lines) {
          const trimmed = line.trim();
          if (!trimmed.startsWith("data: ")) continue;
          try {
            const evt = JSON.parse(trimmed.slice(6));
            switch (evt.type) {
              case "status":
                if (evt.content.includes("Searching")) {
                  setAiProgress(15);
                  setAiPhase("Searching archive...");
                } else if (evt.content.includes("Found")) {
                  setAiProgress(35);
                  setAiPhase(evt.content);
                } else if (evt.content.includes("Analyzing")) {
                  setAiProgress(55);
                  setAiPhase("AI analyzing sources...");
                } else {
                  setAiPhase(evt.content);
                }
                break;
              case "token":
                setAiProgress((p) => Math.min(p + 0.5, 92));
                setAiAnswer((prev) => prev + evt.content);
                break;
              case "tool":
                // Analytical agent ran a SQL query; show it live in Methodology.
                if (evt.metadata?.sql) {
                  setAiProgress((p) => Math.min(p + 5, 70));
                  setAiQueries((prev) => [
                    ...prev,
                    { sql: evt.metadata.sql as string },
                  ]);
                }
                break;
              case "sources":
                setAiProgress(96);
                setAiPhase("Compiling citations...");
                if (evt.metadata?.sources) {
                  setAiSources(evt.metadata.sources);
                }
                // Authoritative SQL list (with row counts) replaces the
                // live-streamed placeholders captured from `tool` events.
                if (Array.isArray(evt.metadata?.sql)) {
                  setAiQueries(evt.metadata.sql as MethodologyQuery[]);
                }
                break;
              case "done":
                setAiProgress(100);
                setAiPhase("Complete");
                break;
            }
          } catch {
            /* malformed SSE line, skip */
          }
        }
      }
    } catch (err: unknown) {
      if (err instanceof Error && err.name === "AbortError") return;
      setAiError(err instanceof Error ? err.message : "Stream failed");
    } finally {
      setAiStreaming(false);
    }
  }, []);

  // Fire both AI stream and hybrid search on submit
  useEffect(() => {
    if (submitted) {
      streamAI(submitted);
    }
    return () => {
      if (abortRef.current) abortRef.current.abort();
    };
  }, [submitted, streamAI]);

  const handleSubmit = (q: string) => {
    setSubmitted(q);
  };

  const aiActive = aiStreaming || aiAnswer || aiError || aiProgress > 0;
  const aiDone = aiProgress === 100 && !aiStreaming;

  return (
    <div className="min-h-screen p-6 md:p-8">
      <div className="max-w-4xl mx-auto">
        <SearchBar
          value={query}
          onChange={setQuery}
          onSubmit={handleSubmit}
          placeholder="Search the UAP Archive..."
          autoFocus
          className="mb-8"
        />

        {!submitted && (
          <div className="glass-card-static p-16 text-center">
            <svg
              width="48"
              height="48"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="1"
              className="mx-auto mb-4 text-[var(--text-dim)]"
            >
              <circle cx="11" cy="11" r="8" />
              <path d="M21 21l-4.35-4.35" />
            </svg>
            <p className="text-[var(--text-secondary)] mb-1">
              Search across 1,000+ declassified documents
            </p>
            <p className="text-xs text-[var(--text-dim)]">
              Try: &quot;Tic Tac encounter&quot;, &quot;Blue Book
              unknowns&quot;, &quot;metamaterials analysis&quot;
            </p>
          </div>
        )}

        {/* AI Answer Section */}
        {submitted && aiActive && (
          <div className="mb-6">
            {aiStreaming && aiProgress < 100 && (
              <div className="mb-2">
                <div className="flex items-center justify-between mb-1">
                  <span className="text-xs text-[var(--text-secondary)]">
                    {aiPhase}
                  </span>
                  <span className="text-xs text-[var(--text-dim)]">
                    {Math.round(aiProgress)}%
                  </span>
                </div>
                <div className="w-full h-1 bg-[var(--glass-bg)] rounded-full overflow-hidden">
                  <div
                    className="h-full bg-[var(--accent-teal)] rounded-full transition-all duration-500 ease-out"
                    style={{ width: `${aiProgress}%` }}
                  />
                </div>
              </div>
            )}
            {aiError && (
              <div className="glass-card-static p-5 border border-red-500/30">
                <p className="text-sm text-red-400">{aiError}</p>
                <p className="text-xs text-[var(--text-dim)] mt-1">
                  The AI service may be temporarily unavailable.
                </p>
              </div>
            )}

            {(aiAnswer || aiDone) && (
              <div className="glass-card-static p-5">
                <div className="flex items-center gap-3 mb-3">
                  <div className="w-6 h-6 rounded-full bg-[var(--accent-teal-dim)] flex items-center justify-center shrink-0">
                    <svg
                      width="14"
                      height="14"
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="var(--accent-teal)"
                      strokeWidth="2"
                    >
                      <path d="M12 2L2 7l10 5 10-5-10-5z" />
                      <path d="M2 17l10 5 10-5" />
                    </svg>
                  </div>
                  <span className="text-sm font-medium text-[var(--text-heading)]">
                    AI Answer
                  </span>
                  {aiDone && (
                    <span className="text-[10px] text-[var(--text-dim)] bg-[var(--glass-bg)] px-2 py-0.5 rounded-full">
                      Powered by GLM-5.1
                    </span>
                  )}
                  <button
                    onClick={() => setAiCollapsed(!aiCollapsed)}
                    className="ml-auto text-xs text-[var(--text-dim)] hover:text-[var(--text-secondary)] transition-colors"
                    aria-label={
                      aiCollapsed ? "Expand AI answer" : "Collapse AI answer"
                    }
                  >
                    {aiCollapsed ? "Expand" : "Collapse"}
                  </button>
                </div>
                {!aiCollapsed && (
                  <>
                    <div className="text-sm text-[var(--text-primary)] leading-relaxed whitespace-pre-wrap">
                      {aiAnswer}
                      {aiStreaming && (
                        <span className="inline-block w-2 h-4 bg-[var(--accent-teal)] animate-pulse ml-0.5" />
                      )}
                    </div>
                    {aiSources.length > 0 && aiDone && (
                      <details className="mt-4 border-t border-[var(--glass-border)] pt-3">
                        <summary className="text-xs uppercase tracking-wider text-[var(--text-dim)] cursor-pointer hover:text-[var(--text-secondary)] transition-colors">
                          Sources ({aiSources.length})
                        </summary>
                        <div className="mt-2 space-y-1">
                          {aiSources.map((src, i) =>
                            src.asset_id ? (
                              <a
                                key={i}
                                href={docHref(src.asset_id, src.page)}
                                className="flex items-center gap-2 text-xs text-[var(--text-secondary)] hover:text-[var(--accent-teal)] transition-colors group"
                              >
                                <span className="text-[var(--accent-teal)]">
                                  [{i + 1}]
                                </span>
                                <span className="truncate group-hover:underline">
                                  {src.title}
                                </span>
                                {src.page != null && (
                                  <span className="text-[var(--text-dim)] shrink-0">
                                    p.{src.page}
                                  </span>
                                )}
                                <span className="text-[var(--text-dim)] ml-auto shrink-0">
                                  {(src.score * 100).toFixed(0)}%
                                </span>
                              </a>
                            ) : (
                              <div
                                key={i}
                                className="flex items-center gap-2 text-xs text-[var(--text-secondary)]"
                              >
                                <span className="text-[var(--accent-teal)]">
                                  [{i + 1}]
                                </span>
                                <span className="truncate">{src.title}</span>
                                <span className="text-[var(--text-dim)] ml-auto shrink-0">
                                  {(src.score * 100).toFixed(0)}%
                                </span>
                              </div>
                            ),
                          )}
                        </div>
                      </details>
                    )}
                    {aiQueries.length > 0 && (
                      <details className="mt-4 border-t border-[var(--glass-border)] pt-3">
                        <summary className="text-xs uppercase tracking-wider text-[var(--text-dim)] cursor-pointer hover:text-[var(--text-secondary)] transition-colors">
                          Methodology — {aiQueries.length} quer
                          {aiQueries.length === 1 ? "y" : "ies"} run
                        </summary>
                        <p className="text-[11px] text-[var(--text-dim)] mt-2 mb-2">
                          This answer was computed by running these read-only SQL
                          queries against the archive database. Numbers are
                          live, not estimated.
                        </p>
                        <div className="mt-2 space-y-2">
                          {aiQueries.map((q, i) => (
                            <div key={i} className="text-xs">
                              <div className="flex items-center gap-2 mb-1">
                                <span className="text-[var(--accent-teal)] font-mono">
                                  [{i + 1}]
                                </span>
                                {q.row_count != null && (
                                  <span className="text-[var(--text-dim)]">
                                    {q.row_count.toLocaleString()} row
                                    {q.row_count === 1 ? "" : "s"}
                                  </span>
                                )}
                                {q.error && (
                                  <span className="text-red-400">
                                    {q.error}
                                  </span>
                                )}
                              </div>
                              <pre className="overflow-x-auto rounded-md bg-[var(--bg-surface)] border border-[var(--glass-border)] p-2.5 text-[11px] leading-relaxed text-[var(--text-secondary)] font-mono whitespace-pre-wrap">
                                {q.sql}
                              </pre>
                            </div>
                          ))}
                        </div>
                      </details>
                    )}
                  </>
                )}
              </div>
            )}
          </div>
        )}

        {/* Document Results */}
        {submitted && (
          <div className="space-y-3">
            {/* Mode toggle */}
            <div className="flex items-center gap-1 mb-1">
              {SEARCH_MODES.map((m) => (
                <button
                  key={m.value}
                  onClick={() => setMode(m.value)}
                  className={`text-xs px-3 py-1 rounded-full transition-colors ${
                    mode === m.value
                      ? "bg-[var(--accent-teal-dim)] text-[var(--accent-teal)] font-medium"
                      : "text-[var(--text-dim)] hover:text-[var(--text-secondary)] hover:bg-[var(--glass-bg)]"
                  }`}
                  aria-pressed={mode === m.value}
                >
                  {m.label}
                </button>
              ))}
            </div>

            {searchLoading && (
              <>
                <SkeletonCard />
                <SkeletonCard />
                <SkeletonCard />
              </>
            )}

            {!searchLoading && rawResults && docGroups.length > 0 && (
              <p className="text-xs text-[var(--text-dim)] mb-2">
                {docGroups.length} document{docGroups.length !== 1 ? "s" : ""}{" "}
                matched
              </p>
            )}
            {!searchLoading && rawResults && docGroups.length === 0 && (
              <div className="glass-card-static p-8 text-center">
                <p className="text-[var(--text-secondary)]">
                  No matching documents found for &quot;{submitted}&quot;
                </p>
              </div>
            )}

            {docGroups.map((g) => (
              <GlassCard
                key={g.asset_id}
                href={docHref(g.asset_id, g.hits[0]?.page_number)}
                className="p-5"
              >
                <div className="flex items-center gap-2 mb-2">
                  <SourceBadge source={g.source_slug} />
                  {g.totalHits > 1 && (
                    <span className="text-xs text-[var(--text-dim)]">
                      {g.totalHits} matching passages
                    </span>
                  )}
                  <span className="text-xs text-[var(--text-dim)] ml-auto">
                    {(g.best * 100).toFixed(0)}% match
                  </span>
                </div>
                <h3 className="text-sm font-medium text-[var(--text-heading)] mb-2">
                  {g.asset_title || g.hits[0]?.text.slice(0, 80) || "Untitled"}
                </h3>
                <p className="text-sm text-[var(--text-secondary)] leading-relaxed line-clamp-3">
                  {g.hits[0]?.text}
                </p>
                {g.hits.some((h) => h.page_number != null) && (
                  <div className="flex flex-wrap items-center gap-1.5 mt-3">
                    {g.hits
                      .filter((h) => h.page_number != null)
                      .map((h) => (
                        <a
                          key={`${g.asset_id}-${h.page_number}`}
                          href={docHref(g.asset_id, h.page_number)}
                          onClick={(e) => e.stopPropagation()}
                          className="text-[11px] px-2 py-0.5 rounded-full bg-[var(--glass-bg)] border border-[var(--glass-border)] text-[var(--text-secondary)] hover:text-[var(--accent-teal)] hover:border-[var(--accent-teal)] transition-colors"
                        >
                          p.{h.page_number}
                        </a>
                      ))}
                  </div>
                )}
              </GlassCard>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

export default function SearchPage() {
  return (
    <Suspense
      fallback={
        <div className="min-h-screen p-8">
          <SkeletonCard />
        </div>
      }
    >
      <SearchContent />
    </Suspense>
  );
}
