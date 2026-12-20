"use client";

import { useAppStore } from "@/lib/store";

const SOURCES = [
  { slug: "all", label: "All Sources" },
  { slug: "FBI", label: "FBI" },
  { slug: "CIA", label: "CIA" },
  { slug: "NSA", label: "NSA" },
  { slug: "DOD", label: "Department of Defense" },
  { slug: "AARO", label: "AARO" },
  { slug: "NAVY", label: "US Navy" },
  { slug: "USAF", label: "US Air Force" },
  { slug: "NARA", label: "National Archives" },
  { slug: "BLUE-BOOK", label: "Project Blue Book" },
  { slug: "DIA", label: "DIA" },
];

const DOCUMENT_TYPES = [
  { value: "pdf", label: "Documents" },
  { value: "video", label: "Videos" },
  { value: "image", label: "Images" },
  { value: "data", label: "Data Files" },
  { value: "markdown", label: "Text/Markdown" },
];

const CLASSIFICATIONS = [
  { value: "unclassified", label: "Unclassified" },
  { value: "declassified", label: "Declassified" },
  { value: "fouo", label: "FOUO" },
  { value: "confidential", label: "Confidential" },
];

interface FilterPanelProps {
  selectedTypes: string[];
  onTypesChange: (types: string[]) => void;
  selectedClassifications: string[];
  onClassificationsChange: (cls: string[]) => void;
  className?: string;
}

export default function FilterPanel({
  selectedTypes,
  onTypesChange,
  selectedClassifications,
  onClassificationsChange,
  className = "",
}: FilterPanelProps) {
  const { selectedSource, setSelectedSource, dateRange, setDateRange } =
    useAppStore();

  const toggleType = (type: string) => {
    if (selectedTypes.includes(type)) {
      onTypesChange(selectedTypes.filter((t) => t !== type));
    } else {
      onTypesChange([...selectedTypes, type]);
    }
  };

  const toggleClassification = (cls: string) => {
    if (selectedClassifications.includes(cls)) {
      onClassificationsChange(selectedClassifications.filter((c) => c !== cls));
    } else {
      onClassificationsChange([...selectedClassifications, cls]);
    }
  };

  return (
    <div className={`glass-card-static p-5 space-y-6 ${className}`}>
      <div>
        <h3 className="text-xs uppercase tracking-wider text-[var(--text-dim)] mb-3 font-medium">
          Source
        </h3>
        <select
          value={selectedSource || "all"}
          onChange={(e) =>
            setSelectedSource(e.target.value === "all" ? null : e.target.value)
          }
          className="glass-input text-sm"
        >
          {SOURCES.map((s) => (
            <option key={s.slug} value={s.slug} className="bg-[var(--bg-card)]">
              {s.label}
            </option>
          ))}
        </select>
      </div>

      <div>
        <h3 className="text-xs uppercase tracking-wider text-[var(--text-dim)] mb-3 font-medium">
          Date Range
        </h3>
        <div className="flex gap-2">
          <input
            type="date"
            value={dateRange[0]?.toISOString().split("T")[0] || ""}
            onChange={(e) =>
              setDateRange([
                e.target.value ? new Date(e.target.value) : null,
                dateRange[1],
              ])
            }
            className="glass-input text-xs flex-1"
          />
          <input
            type="date"
            value={dateRange[1]?.toISOString().split("T")[0] || ""}
            onChange={(e) =>
              setDateRange([
                dateRange[0],
                e.target.value ? new Date(e.target.value) : null,
              ])
            }
            className="glass-input text-xs flex-1"
          />
        </div>
      </div>

      <div>
        <h3 className="text-xs uppercase tracking-wider text-[var(--text-dim)] mb-3 font-medium">
          Type
        </h3>
        <div className="space-y-2">
          {DOCUMENT_TYPES.map((t) => (
            <label
              key={t.value}
              className="flex items-center gap-2 cursor-pointer group"
            >
              <input
                type="checkbox"
                checked={selectedTypes.includes(t.value)}
                onChange={() => toggleType(t.value)}
                className="w-4 h-4 rounded border-[var(--glass-border)] bg-[var(--bg-input)] accent-[var(--accent-teal)]"
              />
              <span className="text-sm text-[var(--text-secondary)] group-hover:text-[var(--text-primary)] transition-colors">
                {t.label}
              </span>
            </label>
          ))}
        </div>
      </div>

      <div>
        <h3 className="text-xs uppercase tracking-wider text-[var(--text-dim)] mb-3 font-medium">
          Classification
        </h3>
        <div className="space-y-2">
          {CLASSIFICATIONS.map((c) => (
            <label
              key={c.value}
              className="flex items-center gap-2 cursor-pointer group"
            >
              <input
                type="checkbox"
                checked={selectedClassifications.includes(c.value)}
                onChange={() => toggleClassification(c.value)}
                className="w-4 h-4 rounded border-[var(--glass-border)] bg-[var(--bg-input)] accent-[var(--accent-teal)]"
              />
              <span className="text-sm text-[var(--text-secondary)] group-hover:text-[var(--text-primary)] transition-colors">
                {c.label}
              </span>
            </label>
          ))}
        </div>
      </div>
    </div>
  );
}
