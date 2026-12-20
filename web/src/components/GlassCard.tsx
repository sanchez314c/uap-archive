"use client";

import Link from "next/link";

interface GlassCardProps {
  children: React.ReactNode;
  className?: string;
  onClick?: () => void;
  href?: string;
  hoverable?: boolean;
}

export default function GlassCard({
  children,
  className = "",
  onClick,
  href,
  hoverable = true,
}: GlassCardProps) {
  const cls = `${hoverable ? "glass-card" : "glass-card-static"} ${className}`;

  if (href) {
    return (
      <Link href={href} className={`${cls} block no-underline`}>
        {children}
      </Link>
    );
  }

  if (onClick) {
    return (
      <button onClick={onClick} className={`${cls} text-left w-full`}>
        {children}
      </button>
    );
  }

  return <div className={cls}>{children}</div>;
}
