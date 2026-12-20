"use client";

const SOURCE_COLORS: Record<string, string> = {
  fbi: "badge-fbi",
  cia: "badge-cia",
  nsa: "badge-nsa",
  dod: "badge-dod",
  aaro: "badge-aaro",
  doa: "badge-doa",
  navy: "badge-navy",
  usaf: "badge-usaf",
  nara: "badge-nara",
  "blue-book": "badge-usaf",
  "project-sign": "badge-usaf",
  "project-grudge": "badge-usaf",
  dia: "badge-cia",
  aatip: "badge-dod",
  pursue: "badge-dod",
};

const SOURCE_LABELS: Record<string, string> = {
  fbi: "FBI",
  cia: "CIA",
  nsa: "NSA",
  dod: "DoD",
  aaro: "AARO",
  doa: "DoA",
  navy: "Navy",
  usaf: "USAF",
  nara: "NARA",
  "blue-book": "Blue Book",
  "project-sign": "Project Sign",
  "project-grudge": "Project Grudge",
  dia: "DIA",
  aatip: "AATIP",
  pursue: "PURSUE",
};

interface SourceBadgeProps {
  source: string;
  className?: string;
  size?: "sm" | "md";
}

export default function SourceBadge({
  source,
  className = "",
  size = "sm",
}: SourceBadgeProps) {
  const slug = source.toLowerCase().replace(/\s+/g, "-");
  const colorClass = SOURCE_COLORS[slug] || "badge-default";
  const label = SOURCE_LABELS[slug] || source;
  const sizeClass = size === "sm" ? "text-xs px-2 py-0.5" : "text-sm px-3 py-1";

  return (
    <span
      className={`${colorClass} ${sizeClass} rounded-full font-medium inline-block ${className}`}
    >
      {label}
    </span>
  );
}
