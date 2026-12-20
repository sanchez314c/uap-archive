"use client";

import useSWR from "swr";
import { getSources, fetcher } from "@/lib/api";
import GlassCard from "@/components/GlassCard";
import SourceBadge from "@/components/SourceBadge";
import { SkeletonGrid } from "@/components/Skeleton";

interface RawSource {
  id: string;
  slug: string;
  name: string;
  country: string;
  url: string | null;
  description: string;
  document_count: number;
}

const FLAG_MAP: Record<string, string> = {
  US: "\u{1f1fa}\u{1f1f8}",
  GB: "\u{1f1ec}\u{1f1e7}",
  FR: "\u{1f1eb}\u{1f1f7}",
  AU: "\u{1f1e6}\u{1f1fa}",
  CA: "\u{1f1e8}\u{1f1e6}",
  BR: "\u{1f1e7}\u{1f1f7}",
  INT: "\u{1f30d}",
};

const CATEGORY_MAP: Record<string, string> = {
  AARO: "US Government",
  DIA: "US Government",
  CIA: "US Government",
  FBI: "US Government",
  NSA: "US Government",
  NAVY: "US Government",
  DOD: "US Government",
  "DOD-IG": "US Government",
  CONGRESS: "US Government",
  FAA: "US Government",
  NASA: "US Government",
  NRC: "US Government",
  PURSUE: "US Government",
  "UK-MOD": "International",
  GEIPAN: "International",
  "AU-NAA": "International",
  NARA: "Archives",
  "BLUE-BOOK": "Archives",
};

export default function SourcesPage() {
  const { data, isLoading } = useSWR<{ sources: RawSource[] }>(
    getSources(),
    fetcher,
  );

  const sources = data?.sources?.filter((s) => s.slug !== "MIXED") || [];
  const grouped: Record<string, RawSource[]> = {};

  for (const source of sources) {
    const cat = CATEGORY_MAP[source.slug] || "Other";
    if (!grouped[cat]) grouped[cat] = [];
    grouped[cat].push(source);
  }

  for (const cat of Object.keys(grouped)) {
    grouped[cat].sort((a, b) => b.document_count - a.document_count);
  }

  const categoryOrder = ["US Government", "International", "Archives", "Other"];
  const orderedCategories = categoryOrder.filter((c) => grouped[c]?.length);

  return (
    <div className="min-h-screen p-6 md:p-8">
      <div className="max-w-6xl mx-auto">
        <h1 className="text-2xl font-bold text-[var(--text-heading)] mb-2">
          Sources
        </h1>
        <p className="text-sm text-[var(--text-secondary)] mb-8">
          {sources.length} agencies and organizations contributing to the
          archive
        </p>

        {isLoading && <SkeletonGrid count={6} />}

        {orderedCategories.map((category) => (
          <div key={category} className="mb-10">
            <h2 className="text-xs uppercase tracking-widest text-[var(--text-dim)] mb-4 font-medium">
              {category}
            </h2>
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
              {grouped[category].map((source) => (
                <GlassCard
                  key={source.slug}
                  href={`/browse?source=${source.slug}`}
                  className="p-5"
                >
                  <div className="flex items-center gap-3 mb-3">
                    <span className="text-xl">
                      {FLAG_MAP[source.country] || "\u{1f30d}"}
                    </span>
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2">
                        <SourceBadge source={source.slug} />
                      </div>
                      <div className="text-sm font-medium text-[var(--text-heading)] mt-1 truncate">
                        {source.name}
                      </div>
                    </div>
                  </div>
                  <p className="text-xs text-[var(--text-secondary)] line-clamp-2 mb-3">
                    {source.description}
                  </p>
                  <div className="text-xs text-[var(--text-dim)]">
                    {source.document_count.toLocaleString()} documents
                  </div>
                </GlassCard>
              ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
