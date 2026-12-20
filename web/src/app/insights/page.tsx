"use client";

import { useEffect, useState } from "react";
import GlassCard from "@/components/GlassCard";

const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:47143/api";

interface InsightData {
  top_entities: { name: string; entity_type: string; mention_count: number }[];
  top_people: { name: string; mentions: number }[];
  top_organizations: { name: string; mentions: number }[];
  top_locations: { name: string; mentions: number }[];
  sighting_by_year: { year: number; count: number }[];
  sighting_shapes: { shape: string; count: number }[];
  top_states: { state: string; count: number }[];
  source_distribution: {
    source_slug: string;
    asset_type: string;
    count: number;
  }[];
}

function BarChart({
  items,
  labelKey,
  valueKey,
  color,
  maxItems = 10,
  makeHref,
}: {
  items: Record<string, unknown>[];
  labelKey: string;
  valueKey: string;
  color: string;
  maxItems?: number;
  makeHref?: (label: string) => string;
}) {
  const filtered = items
    .filter((i) => (i[labelKey] as string)?.trim())
    .slice(0, maxItems);
  if (!filtered.length)
    return <p className="text-sm text-[var(--text-dim)]">No data yet</p>;
  const max = Math.max(...filtered.map((i) => i[valueKey] as number));

  return (
    <div className="space-y-1.5">
      {filtered.map((item, idx) => {
        const label = (item[labelKey] as string) || "Unknown";
        const val = item[valueKey] as number;
        const pct = max > 0 ? (val / max) * 100 : 0;
        const row = (
          <>
            <span
              className={`w-28 truncate text-right ${makeHref ? "text-[var(--text-secondary)] group-hover:text-[var(--accent-teal)] transition-colors" : "text-[var(--text-secondary)]"}`}
            >
              {label}
            </span>
            <div
              className="flex-1 h-4 rounded-sm overflow-hidden"
              style={{ background: "rgba(255,255,255,0.03)" }}
            >
              <div
                className="h-full rounded-sm transition-all duration-500"
                style={{ width: `${pct}%`, background: color, opacity: 0.7 }}
              />
            </div>
            <span className="w-16 text-right text-[var(--text-dim)] tabular-nums">
              {val.toLocaleString()}
            </span>
          </>
        );
        return makeHref ? (
          <a
            key={idx}
            href={makeHref(label)}
            title={`Search the archive for "${label}"`}
            className="flex items-center gap-2 text-xs group"
          >
            {row}
          </a>
        ) : (
          <div key={idx} className="flex items-center gap-2 text-xs">
            {row}
          </div>
        );
      })}
    </div>
  );
}

const searchHref = (label: string) =>
  `/search?q=${encodeURIComponent(label)}`;

function YearChart({ data }: { data: { year: number; count: number }[] }) {
  if (!data.length) return null;
  const max = Math.max(...data.map((d) => d.count));
  const decades = data.filter((d) => d.year >= 1950);

  return (
    <div className="flex items-end gap-px h-32">
      {decades.map((d, idx) => {
        const pct = max > 0 ? (d.count / max) * 100 : 0;
        return (
          <div
            key={idx}
            className="flex-1 min-w-[2px] rounded-t-sm transition-all duration-300 group relative"
            style={{
              height: `${pct}%`,
              background:
                d.count === max ? "var(--accent-teal)" : "rgba(20,184,166,0.4)",
            }}
            title={`${d.year}: ${d.count.toLocaleString()} sightings`}
          />
        );
      })}
    </div>
  );
}

export default function InsightsPage() {
  const [data, setData] = useState<InsightData | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetch(`${API}/insights/computed`)
      .then((r) => {
        if (!r.ok) throw new Error(`API error: ${r.statusText}`);
        return r.json();
      })
      .then(setData)
      .catch((err) => {
        console.error("Failed to load insights:", err);
      })
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="min-h-screen p-6 md:p-8">
        <div className="max-w-6xl mx-auto">
          <div className="skeleton h-8 w-32 mb-2" />
          <div className="skeleton h-4 w-64 mb-8" />
          <div className="glass-card-static p-6 mb-6">
            <div className="skeleton h-5 w-48 mb-4" />
            <div className="skeleton h-32 w-full rounded-lg" />
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {Array.from({ length: 4 }).map((_, i) => (
              <div key={i} className="glass-card-static p-6 space-y-3">
                <div className="skeleton h-4 w-40" />
                <div className="skeleton h-4 w-full" />
                <div className="skeleton h-4 w-5/6" />
                <div className="skeleton h-4 w-3/4" />
                <div className="skeleton h-4 w-4/5" />
              </div>
            ))}
          </div>
        </div>
      </div>
    );
  }

  if (!data) {
    return (
      <div className="min-h-screen p-6 md:p-8">
        <div className="max-w-6xl mx-auto">
          <h1 className="text-2xl font-bold text-[var(--text-heading)] mb-6">
            Insights
          </h1>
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
                <path d="M2 3h6a4 4 0 014 4v14a3 3 0 00-3-3H2z" />
                <path d="M22 3h-6a4 4 0 00-4 4v14a3 3 0 013-3h7z" />
              </svg>
            </div>
            <p className="text-[var(--text-secondary)]">
              Unable to load insights data.
            </p>
            <p className="text-xs text-[var(--text-dim)] mt-2">
              The API server may not be running. Start the backend to see live
              analytics.
            </p>
          </div>
        </div>
      </div>
    );
  }

  const peakYear = data.sighting_by_year.length
    ? data.sighting_by_year.reduce((a, b) => (a.count > b.count ? a : b))
    : null;

  const totalSightings = data.sighting_by_year.reduce(
    (sum, d) => sum + d.count,
    0,
  );

  return (
    <div className="min-h-screen p-6 md:p-8">
      <div className="max-w-6xl mx-auto">
        <h1 className="text-2xl font-bold text-[var(--text-heading)] mb-2">
          Insights
        </h1>
        <p className="text-sm text-[var(--text-secondary)] mb-8">
          Live analysis of {totalSightings.toLocaleString()} sightings,{" "}
          {data.top_entities.length > 0 ? "thousands of" : "zero"} extracted
          entities, and the full document corpus
        </p>

        {/* Sighting Timeline */}
        <GlassCard hoverable={false} className="p-6 mb-6">
          <h2 className="text-lg font-medium text-[var(--text-heading)] mb-1">
            Sighting Activity Timeline
          </h2>
          <p className="text-xs text-[var(--text-dim)] mb-4">
            {data.sighting_by_year.length} years of data
            {peakYear &&
              ` / Peak: ${peakYear.year} (${peakYear.count.toLocaleString()} reports)`}
          </p>
          <YearChart data={data.sighting_by_year} />
          <div className="flex justify-between text-[10px] text-[var(--text-dim)] mt-1 px-1">
            <span>
              {data.sighting_by_year.find((d) => d.year >= 1950)?.year || ""}
            </span>
            <span>
              {data.sighting_by_year[data.sighting_by_year.length - 1]?.year ||
                ""}
            </span>
          </div>
        </GlassCard>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-6">
          {/* Top Entities */}
          <GlassCard hoverable={false} className="p-6">
            <h3 className="text-sm font-medium text-[var(--text-heading)] mb-3">
              Most Referenced Entities
            </h3>
            <BarChart
              items={data.top_entities}
              labelKey="name"
              valueKey="mention_count"
              color="var(--accent-teal)"
              makeHref={searchHref}
            />
          </GlassCard>

          {/* Sighting Shapes */}
          <GlassCard hoverable={false} className="p-6">
            <h3 className="text-sm font-medium text-[var(--text-heading)] mb-3">
              Reported Object Shapes
            </h3>
            <BarChart
              items={data.sighting_shapes}
              labelKey="shape"
              valueKey="count"
              color="var(--accent-purple)"
              maxItems={12}
            />
          </GlassCard>

          {/* Top States */}
          <GlassCard hoverable={false} className="p-6">
            <h3 className="text-sm font-medium text-[var(--text-heading)] mb-3">
              Top Sighting States
            </h3>
            <BarChart
              items={data.top_states}
              labelKey="state"
              valueKey="count"
              color="var(--accent-blue)"
            />
          </GlassCard>

          {/* Top People */}
          <GlassCard hoverable={false} className="p-6">
            <h3 className="text-sm font-medium text-[var(--text-heading)] mb-3">
              Most Referenced People
            </h3>
            <BarChart
              items={data.top_people}
              labelKey="name"
              valueKey="mentions"
              color="var(--warning)"
              makeHref={searchHref}
            />
          </GlassCard>

          {/* Organizations */}
          <GlassCard hoverable={false} className="p-6">
            <h3 className="text-sm font-medium text-[var(--text-heading)] mb-3">
              Top Organizations
            </h3>
            <BarChart
              items={data.top_organizations}
              labelKey="name"
              valueKey="mentions"
              color="var(--accent-teal)"
              makeHref={searchHref}
            />
          </GlassCard>

          {/* Locations */}
          <GlassCard hoverable={false} className="p-6">
            <h3 className="text-sm font-medium text-[var(--text-heading)] mb-3">
              Top Locations in Documents
            </h3>
            <BarChart
              items={data.top_locations}
              labelKey="name"
              valueKey="mentions"
              color="var(--accent-blue)"
              makeHref={searchHref}
            />
          </GlassCard>
        </div>

        {/* How it works */}
        <div className="mt-8">
          <h2 className="text-lg font-semibold text-[var(--text-heading)] mb-4">
            How It Works
          </h2>
          <GlassCard hoverable={false} className="p-6">
            <div className="space-y-4 text-sm text-[var(--text-secondary)]">
              <div className="flex gap-3">
                <div className="w-6 h-6 rounded-full bg-[var(--accent-teal-dim)] flex items-center justify-center flex-shrink-0 text-xs text-[var(--accent-teal)] font-medium">
                  1
                </div>
                <p>
                  Documents are ingested, OCR-processed, and chunked into
                  semantic units with citation tracking.
                </p>
              </div>
              <div className="flex gap-3">
                <div className="w-6 h-6 rounded-full bg-[var(--accent-teal-dim)] flex items-center justify-center flex-shrink-0 text-xs text-[var(--accent-teal)] font-medium">
                  2
                </div>
                <p>
                  Named Entity Recognition extracts people, organizations,
                  locations, programs, and phenomena from every chunk.
                </p>
              </div>
              <div className="flex gap-3">
                <div className="w-6 h-6 rounded-full bg-[var(--accent-teal-dim)] flex items-center justify-center flex-shrink-0 text-xs text-[var(--accent-teal)] font-medium">
                  3
                </div>
                <p>
                  Vector embeddings enable semantic search across the full
                  corpus, finding conceptually related content.
                </p>
              </div>
              <div className="flex gap-3">
                <div className="w-6 h-6 rounded-full bg-[var(--accent-teal-dim)] flex items-center justify-center flex-shrink-0 text-xs text-[var(--accent-teal)] font-medium">
                  4
                </div>
                <p>
                  Statistical analysis surfaces patterns in sighting reports,
                  entity co-occurrences, and document distributions.
                </p>
              </div>
            </div>
          </GlassCard>
        </div>
      </div>
    </div>
  );
}
