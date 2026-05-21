'use client';

import { useEffect, useRef, useState } from 'react';

interface StatCounterProps {
  value: number;
  label: string;
  icon: React.ReactNode;
  suffix?: string;
  duration?: number;
}

export default function StatCounter({ value, label, icon, suffix = '', duration = 2000 }: StatCounterProps) {
  const [display, setDisplay] = useState(0);
  const ref = useRef<HTMLDivElement>(null);
  const hasAnimated = useRef(false);

  useEffect(() => {
    if (value === 0 || hasAnimated.current) return;

    const observer = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting && !hasAnimated.current && value > 0) {
          hasAnimated.current = true;
          const start = performance.now();

          const animate = (now: number) => {
            const elapsed = now - start;
            const progress = Math.min(elapsed / duration, 1);
            const eased = 1 - Math.pow(1 - progress, 3);
            setDisplay(Math.floor(eased * value));
            if (progress < 1) requestAnimationFrame(animate);
          };

          requestAnimationFrame(animate);
        }
      },
      { threshold: 0.3 }
    );

    if (ref.current) observer.observe(ref.current);
    return () => observer.disconnect();
  }, [value, duration]);

  const formatted = display.toLocaleString();

  return (
    <div ref={ref} className="flex flex-col items-center gap-2 animate-count">
      <div className="text-[var(--accent-teal)] mb-1">{icon}</div>
      <div className="text-3xl font-bold text-[var(--text-heading)] tabular-nums">
        {formatted}{suffix}
      </div>
      <div className="text-sm text-[var(--text-secondary)] uppercase tracking-wider">
        {label}
      </div>
    </div>
  );
}
