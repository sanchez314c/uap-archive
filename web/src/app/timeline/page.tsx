'use client';

import { useState, useRef, useEffect } from 'react';
import GlassCard from '@/components/GlassCard';

interface TimelineEvent {
  year: number;
  month?: number;
  title: string;
  description: string;
  category: string;
  color: string;
}

const EVENTS: TimelineEvent[] = [
  {
    year: 1947,
    month: 6,
    title: 'Kenneth Arnold Sighting',
    description: 'Pilot Kenneth Arnold reports nine unusual objects flying in formation near Mount Rainier, Washington. The term "flying saucers" enters the public lexicon.',
    category: 'Incident',
    color: 'var(--accent-teal)',
  },
  {
    year: 1947,
    month: 7,
    title: 'Roswell Incident',
    description: 'US Army Air Forces recovers debris from a crashed object near Roswell, New Mexico. Initially described as a "flying disc," later retracted as a weather balloon.',
    category: 'Incident',
    color: 'var(--accent-teal)',
  },
  {
    year: 1948,
    title: 'Project Sign',
    description: 'USAF establishes Project Sign, the first official government investigation into UFO reports. Its classified "Estimate of the Situation" reportedly concludes some UFOs are interplanetary.',
    category: 'Program',
    color: 'var(--accent-blue)',
  },
  {
    year: 1949,
    title: 'Project Grudge',
    description: 'Project Sign is reorganized as Project Grudge with a more skeptical mandate. Many reports are explained away as misidentifications or psychological phenomena.',
    category: 'Program',
    color: 'var(--accent-blue)',
  },
  {
    year: 1952,
    title: 'Project Blue Book Begins',
    description: 'The USAF launches Project Blue Book, the longest-running official UFO investigation. Over its lifetime, it will investigate 12,618 sightings.',
    category: 'Program',
    color: 'var(--accent-blue)',
  },
  {
    year: 1952,
    month: 7,
    title: 'Washington D.C. UFO Flap',
    description: 'Multiple radar contacts and visual sightings over Washington D.C. on consecutive weekends. Air Force jets scrambled. National press conference held.',
    category: 'Incident',
    color: 'var(--accent-teal)',
  },
  {
    year: 1966,
    title: 'Condon Committee',
    description: 'The University of Colorado begins the Condon Study, an Air Force-funded scientific investigation of UFOs led by physicist Edward Condon.',
    category: 'Study',
    color: 'var(--accent-purple)',
  },
  {
    year: 1969,
    title: 'Project Blue Book Ends',
    description: 'Following the Condon Report, Project Blue Book closes. Its final report: 701 sightings remain "unidentified." No further official investigation for decades.',
    category: 'Program',
    color: 'var(--accent-blue)',
  },
  {
    year: 2007,
    title: 'AAWSAP/AATIP',
    description: 'The Pentagon establishes the Advanced Aerospace Weapon System Applications Program (AAWSAP), later known as AATIP, to study UAP encounters by military personnel.',
    category: 'Program',
    color: 'var(--accent-blue)',
  },
  {
    year: 2017,
    month: 12,
    title: 'NYT Disclosure',
    description: 'The New York Times reveals the existence of AATIP and publishes three Navy UAP videos (FLIR1, Gimbal, GoFast). The modern UAP era begins.',
    category: 'Disclosure',
    color: 'var(--warning)',
  },
  {
    year: 2020,
    month: 4,
    title: 'Pentagon Releases UAP Videos',
    description: 'The Department of Defense officially releases three UAP videos previously leaked. Confirms the videos are authentic and were taken by Navy personnel.',
    category: 'Disclosure',
    color: 'var(--warning)',
  },
  {
    year: 2021,
    month: 6,
    title: 'ODNI Preliminary Assessment',
    description: 'Office of the Director of National Intelligence releases preliminary UAP assessment to Congress. Documents 144 incidents, most unexplained.',
    category: 'Report',
    color: 'var(--success)',
  },
  {
    year: 2022,
    month: 7,
    title: 'AARO Established',
    description: 'The All-Domain Anomaly Resolution Office (AARO) is created under the DoD to coordinate UAP investigation across all military branches.',
    category: 'Program',
    color: 'var(--accent-blue)',
  },
  {
    year: 2023,
    month: 7,
    title: 'Grusch Testimony',
    description: 'Intelligence officer David Grusch testifies before Congress alleging the US government possesses non-human craft and biologics. Major media coverage follows.',
    category: 'Disclosure',
    color: 'var(--warning)',
  },
  {
    year: 2024,
    month: 3,
    title: 'AARO Historical Report',
    description: 'AARO publishes Volume 1 of its historical review of US government UAP investigations dating back to 1945. Finds no evidence of cover-up but acknowledges gaps.',
    category: 'Report',
    color: 'var(--success)',
  },
  {
    year: 2024,
    month: 12,
    title: 'PURSUE Program Revealed',
    description: 'Details of the Pentagon PURSUE program are declassified, revealing advanced sensor arrays deployed for UAP detection and tracking.',
    category: 'Program',
    color: 'var(--accent-blue)',
  },
];

export default function TimelinePage() {
  const [selected, setSelected] = useState<TimelineEvent | null>(null);
  const scrollRef = useRef<HTMLDivElement>(null);

  const minYear = EVENTS[0].year;
  const maxYear = EVENTS[EVENTS.length - 1].year;
  const yearRange = maxYear - minYear;

  const categoryColors: Record<string, string> = {
    Incident: 'var(--accent-teal)',
    Program: 'var(--accent-blue)',
    Study: 'var(--accent-purple)',
    Disclosure: 'var(--warning)',
    Report: 'var(--success)',
  };

  return (
    <div className="min-h-screen p-6 md:p-8">
      <div className="max-w-7xl mx-auto">
        <h1 className="text-2xl font-bold text-[var(--text-heading)] mb-2">Timeline</h1>
        <p className="text-sm text-[var(--text-secondary)] mb-4">
          Key events in UAP history from {minYear} to present
        </p>

        {/* Category legend */}
        <div className="flex flex-wrap gap-4 mb-8">
          {Object.entries(categoryColors).map(([cat, color]) => (
            <div key={cat} className="flex items-center gap-2 text-xs text-[var(--text-secondary)]">
              <div className="w-3 h-3 rounded-full" style={{ backgroundColor: color }} />
              {cat}
            </div>
          ))}
        </div>

        {/* Timeline scroll area */}
        <div ref={scrollRef} className="overflow-x-auto pb-4 mb-8">
          <div className="relative" style={{ minWidth: `${yearRange * 60 + 200}px`, height: '300px' }}>
            {/* Timeline line */}
            <div className="absolute top-1/2 left-0 right-0 h-px bg-[var(--glass-border)]" />

            {/* Year markers */}
            {Array.from({ length: Math.floor(yearRange / 10) + 1 }).map((_, i) => {
              const year = minYear + i * 10;
              const left = ((year - minYear) / yearRange) * 100;
              return (
                <div
                  key={year}
                  className="absolute top-1/2 -translate-y-1/2"
                  style={{ left: `${left}%` }}
                >
                  <div className="w-px h-4 bg-[var(--text-dim)] mx-auto" />
                  <div className="text-[10px] text-[var(--text-dim)] mt-2 text-center -ml-4 w-8">
                    {year}
                  </div>
                </div>
              );
            })}

            {/* Events */}
            {EVENTS.map((event, i) => {
              const left = ((event.year - minYear) / yearRange) * 100;
              const isTop = i % 2 === 0;
              return (
                <button
                  key={`${event.year}-${event.title}`}
                  onClick={() => setSelected(event)}
                  className={`absolute group transition-transform hover:scale-110 ${
                    selected?.title === event.title ? 'scale-110' : ''
                  }`}
                  style={{
                    left: `${left}%`,
                    top: isTop ? '20%' : '60%',
                  }}
                >
                  <div
                    className="w-4 h-4 rounded-full border-2 border-[var(--bg-void)]"
                    style={{ backgroundColor: event.color }}
                  />
                  <div className={`absolute whitespace-nowrap text-[10px] text-[var(--text-secondary)] group-hover:text-[var(--text-primary)] ${
                    isTop ? 'bottom-full mb-1' : 'top-full mt-1'
                  } left-1/2 -translate-x-1/2`}>
                    {event.year}
                  </div>
                </button>
              );
            })}
          </div>
        </div>

        {/* Event detail */}
        {selected ? (
          <GlassCard hoverable={false} className="p-6 max-w-2xl">
            <div className="flex items-center gap-3 mb-3">
              <div
                className="w-3 h-3 rounded-full flex-shrink-0"
                style={{ backgroundColor: selected.color }}
              />
              <span className="text-xs uppercase tracking-wider text-[var(--text-dim)]">
                {selected.category}
              </span>
              <span className="text-xs text-[var(--text-dim)]">
                {selected.month ? `${selected.month}/${selected.year}` : selected.year}
              </span>
            </div>
            <h3 className="text-lg font-semibold text-[var(--text-heading)] mb-2">
              {selected.title}
            </h3>
            <p className="text-sm text-[var(--text-secondary)] leading-relaxed">
              {selected.description}
            </p>
          </GlassCard>
        ) : (
          <div className="glass-card-static p-8 text-center max-w-2xl">
            <p className="text-sm text-[var(--text-muted)]">
              Click an event on the timeline to see details
            </p>
          </div>
        )}

        {/* Full event list */}
        <div className="mt-12">
          <h2 className="text-lg font-semibold text-[var(--text-heading)] mb-4">All Events</h2>
          <div className="space-y-3">
            {EVENTS.map((event) => (
              <GlassCard
                key={`${event.year}-${event.title}-list`}
                onClick={() => setSelected(event)}
                className={`p-4 flex items-start gap-4 cursor-pointer ${
                  selected?.title === event.title ? 'border-[var(--accent-teal)] !important' : ''
                }`}
              >
                <div className="flex-shrink-0 pt-1">
                  <div
                    className="w-3 h-3 rounded-full"
                    style={{ backgroundColor: event.color }}
                  />
                </div>
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2 mb-1">
                    <span className="text-sm font-medium text-[var(--text-heading)]">
                      {event.title}
                    </span>
                    <span className="text-xs text-[var(--text-dim)]">
                      {event.month ? `${event.month}/${event.year}` : event.year}
                    </span>
                  </div>
                  <p className="text-xs text-[var(--text-secondary)] line-clamp-2">
                    {event.description}
                  </p>
                </div>
              </GlassCard>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
