"use client";

import { useState } from "react";
import GlassCard from "@/components/GlassCard";

interface Program {
  id: string;
  name: string;
  agency: string;
  start_year: number;
  end_year: number | null;
  status: "active" | "concluded" | "classified";
  description: string;
  successor_id: string | null;
}

const PROGRAMS: Program[] = [
  {
    id: "sign",
    name: "Project Sign",
    agency: "US Air Force",
    start_year: 1948,
    end_year: 1949,
    status: "concluded",
    description:
      'First official USAF investigation into UFO reports. Classified "Estimate of the Situation" reportedly concluded interplanetary origin. Recommendation rejected by USAF Chief of Staff Gen. Vandenberg.',
    successor_id: "grudge",
  },
  {
    id: "grudge",
    name: "Project Grudge",
    agency: "US Air Force",
    start_year: 1949,
    end_year: 1952,
    status: "concluded",
    description:
      "Successor to Project Sign with a more skeptical mandate. Most reports explained as misidentification, hoaxes, or psychological phenomena. Criticized for dismissive approach.",
    successor_id: "blue-book",
  },
  {
    id: "blue-book",
    name: "Project Blue Book",
    agency: "US Air Force",
    start_year: 1952,
    end_year: 1969,
    status: "concluded",
    description:
      'Longest-running official UFO investigation. Investigated 12,618 sightings over 17 years. 701 cases remain "unidentified." Closed following the Condon Report with no successor for decades.',
    successor_id: null,
  },
  {
    id: "aawsap",
    name: "AAWSAP",
    agency: "Defense Intelligence Agency",
    start_year: 2007,
    end_year: 2012,
    status: "concluded",
    description:
      "Advanced Aerospace Weapon System Applications Program. Funded $22M to Bigelow Aerospace Advanced Space Studies (BAASS) to investigate UAP and related phenomena at Skinwalker Ranch and beyond.",
    successor_id: "aatip",
  },
  {
    id: "aatip",
    name: "AATIP",
    agency: "Department of Defense",
    start_year: 2012,
    end_year: 2017,
    status: "concluded",
    description:
      'Advanced Aerospace Threat Identification Program. Led by Luis Elizondo within OUSD(I). Investigated military UAP encounters including the USS Nimitz "Tic Tac" incident. Existence revealed by NYT in December 2017.',
    successor_id: "uaptf",
  },
  {
    id: "uaptf",
    name: "UAPTF",
    agency: "US Navy / ODNI",
    start_year: 2020,
    end_year: 2022,
    status: "concluded",
    description:
      "Unidentified Aerial Phenomena Task Force. Established under the Secretary of the Navy to standardize UAP reporting and investigation. Produced the June 2021 Preliminary Assessment to Congress.",
    successor_id: "aaro",
  },
  {
    id: "aaro",
    name: "AARO",
    agency: "Department of Defense",
    start_year: 2022,
    end_year: null,
    status: "active",
    description:
      "All-Domain Anomaly Resolution Office. Coordinates UAP investigation across all DoD components and IC. Publishes annual reports to Congress. Maintains the official UAP reporting mechanism for military and civilian government personnel.",
    successor_id: null,
  },
  {
    id: "pursue",
    name: "PURSUE",
    agency: "Department of Defense",
    start_year: 2023,
    end_year: null,
    status: "active",
    description:
      "Pentagon program deploying advanced sensor arrays specifically designed for UAP detection and tracking. Technical details declassified in late 2024. Operates in coordination with AARO.",
    successor_id: null,
  },
];

const statusColors: Record<
  string,
  { bg: string; text: string; label: string }
> = {
  active: {
    bg: "rgba(16,185,129,0.12)",
    text: "var(--success)",
    label: "Active",
  },
  concluded: {
    bg: "rgba(156,163,175,0.12)",
    text: "var(--text-secondary)",
    label: "Concluded",
  },
  classified: {
    bg: "rgba(245,158,11,0.12)",
    text: "var(--warning)",
    label: "Classified",
  },
};

export default function ProgramsPage() {
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const selected = PROGRAMS.find((p) => p.id === selectedId);

  const minYear = Math.min(...PROGRAMS.map((p) => p.start_year));
  const maxYear = new Date().getFullYear() + 1;
  const yearSpan = maxYear - minYear;

  return (
    <div className="min-h-screen p-6 md:p-8">
      <div className="max-w-6xl mx-auto">
        <h1 className="text-2xl font-bold text-[var(--text-heading)] mb-2">
          Programs
        </h1>
        <p className="text-sm text-[var(--text-secondary)] mb-8">
          Official US government UAP investigation programs from 1948 to present
        </p>

        {/* Visual timeline */}
        <div className="glass-card-static p-6 mb-8 overflow-x-auto">
          <div
            className="relative min-w-[700px]"
            style={{ height: `${PROGRAMS.length * 52 + 40}px` }}
          >
            {/* Year markers */}
            {Array.from({ length: Math.floor(yearSpan / 10) + 1 }).map(
              (_, i) => {
                const year = minYear + i * 10;
                const left = ((year - minYear) / yearSpan) * 100;
                return (
                  <div
                    key={year}
                    className="absolute top-0 bottom-0"
                    style={{ left: `${left}%` }}
                  >
                    <div className="w-px h-full bg-[var(--glass-border)] opacity-50" />
                    <div className="text-[10px] text-[var(--text-dim)] mt-1 -ml-3">
                      {year}
                    </div>
                  </div>
                );
              },
            )}

            {/* Program bars */}
            {PROGRAMS.map((program, i) => {
              const left = ((program.start_year - minYear) / yearSpan) * 100;
              const end = program.end_year || maxYear;
              const width = ((end - program.start_year) / yearSpan) * 100;
              const status = statusColors[program.status];

              return (
                <button
                  key={program.id}
                  onClick={() => setSelectedId(program.id)}
                  className={`absolute flex items-center transition-opacity ${
                    selectedId && selectedId !== program.id
                      ? "opacity-40"
                      : "opacity-100"
                  }`}
                  style={{
                    left: `${left}%`,
                    width: `${Math.max(width, 2)}%`,
                    top: `${i * 52 + 8}px`,
                    height: "36px",
                  }}
                >
                  <div
                    className="h-full w-full rounded-md border flex items-center px-3 gap-2 overflow-hidden"
                    style={{
                      backgroundColor: status.bg,
                      borderColor: status.text,
                    }}
                  >
                    <span
                      className="text-xs font-medium truncate"
                      style={{ color: status.text }}
                    >
                      {program.name}
                    </span>
                  </div>
                </button>
              );
            })}

            {/* Succession arrows */}
            {PROGRAMS.filter((p) => p.successor_id).map((program) => {
              const successor = PROGRAMS.find(
                (p) => p.id === program.successor_id,
              );
              if (!successor) return null;
              const fromX =
                (((program.end_year || maxYear) - minYear) / yearSpan) * 100;
              const toX = ((successor.start_year - minYear) / yearSpan) * 100;
              const fromY = PROGRAMS.indexOf(program) * 52 + 26;
              const toY = PROGRAMS.indexOf(successor) * 52 + 26;

              if (Math.abs(fromX - toX) < 1 && Math.abs(fromY - toY) < 52)
                return null;

              return (
                <svg
                  key={`${program.id}-${successor.id}`}
                  className="absolute top-0 left-0 w-full h-full pointer-events-none"
                  style={{ overflow: "visible" }}
                >
                  <line
                    x1={`${fromX}%`}
                    y1={fromY}
                    x2={`${toX}%`}
                    y2={toY}
                    stroke="var(--text-dim)"
                    strokeWidth="1"
                    strokeDasharray="4 4"
                    opacity="0.5"
                  />
                </svg>
              );
            })}
          </div>
        </div>

        {/* Selected program detail */}
        {selected && (
          <GlassCard hoverable={false} className="p-6 mb-8">
            <div className="flex items-center gap-3 mb-3">
              <h3 className="text-lg font-semibold text-[var(--text-heading)]">
                {selected.name}
              </h3>
              <span
                className="text-xs px-2 py-0.5 rounded-full"
                style={{
                  backgroundColor: statusColors[selected.status].bg,
                  color: statusColors[selected.status].text,
                }}
              >
                {statusColors[selected.status].label}
              </span>
            </div>
            <div className="grid grid-cols-3 gap-4 mb-4 text-sm">
              <div>
                <span className="text-[var(--text-dim)] text-xs">Agency</span>
                <div className="text-[var(--text-primary)]">
                  {selected.agency}
                </div>
              </div>
              <div>
                <span className="text-[var(--text-dim)] text-xs">Duration</span>
                <div className="text-[var(--text-primary)]">
                  {selected.start_year} - {selected.end_year || "Present"}
                </div>
              </div>
              <div>
                <span className="text-[var(--text-dim)] text-xs">
                  Successor
                </span>
                <div className="text-[var(--text-primary)]">
                  {selected.successor_id
                    ? PROGRAMS.find((p) => p.id === selected.successor_id)
                        ?.name || "Unknown"
                    : "None"}
                </div>
              </div>
            </div>
            <p className="text-sm text-[var(--text-secondary)] leading-relaxed">
              {selected.description}
            </p>
            <a
              href={`/search?q=${encodeURIComponent(selected.name)}`}
              className="inline-flex items-center gap-1.5 mt-4 text-xs text-[var(--accent-teal)] hover:underline"
            >
              Explore {selected.name} documents
              <svg
                width="12"
                height="12"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2"
              >
                <line x1="5" y1="12" x2="19" y2="12" />
                <polyline points="12 5 19 12 12 19" />
              </svg>
            </a>
          </GlassCard>
        )}

        {/* Program cards list */}
        <h2 className="text-lg font-semibold text-[var(--text-heading)] mb-4">
          All Programs
        </h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {PROGRAMS.map((program) => {
            const status = statusColors[program.status];
            return (
              <GlassCard
                key={program.id}
                onClick={() => setSelectedId(program.id)}
                className={`p-5 cursor-pointer ${
                  selectedId === program.id ? "border-[var(--accent-teal)]" : ""
                }`}
              >
                <div className="flex items-center justify-between mb-2">
                  <h3 className="text-sm font-medium text-[var(--text-heading)]">
                    {program.name}
                  </h3>
                  <span
                    className="text-[10px] px-2 py-0.5 rounded-full"
                    style={{ backgroundColor: status.bg, color: status.text }}
                  >
                    {status.label}
                  </span>
                </div>
                <div className="text-xs text-[var(--text-dim)] mb-2">
                  {program.agency} | {program.start_year} -{" "}
                  {program.end_year || "Present"}
                </div>
                <p className="text-xs text-[var(--text-secondary)] line-clamp-2">
                  {program.description}
                </p>
              </GlassCard>
            );
          })}
        </div>
      </div>
    </div>
  );
}
