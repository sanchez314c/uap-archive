"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useAppStore } from "@/lib/store";

interface NavItem {
  href: string;
  label: string;
  icon: React.ReactNode;
  section?: string;
}

const navItems: NavItem[] = [
  {
    href: "/",
    label: "Home",
    section: "Main",
    icon: (
      <svg
        width="20"
        height="20"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.5"
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        <path d="M3 9l9-7 9 7v11a2 2 0 01-2 2H5a2 2 0 01-2-2z" />
        <polyline points="9 22 9 12 15 12 15 22" />
      </svg>
    ),
  },
  {
    href: "/browse",
    label: "Browse",
    icon: (
      <svg
        width="20"
        height="20"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.5"
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        <rect x="3" y="3" width="7" height="7" />
        <rect x="14" y="3" width="7" height="7" />
        <rect x="14" y="14" width="7" height="7" />
        <rect x="3" y="14" width="7" height="7" />
      </svg>
    ),
  },
  {
    href: "/videos",
    label: "Videos",
    icon: (
      <svg
        width="20"
        height="20"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.5"
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        <polygon points="23 7 16 12 23 17 23 7" />
        <rect x="1" y="5" width="15" height="14" rx="2" />
      </svg>
    ),
  },
  {
    href: "/images",
    label: "Images",
    icon: (
      <svg
        width="20"
        height="20"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.5"
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        <rect x="3" y="3" width="18" height="18" rx="2" />
        <circle cx="8.5" cy="8.5" r="1.5" />
        <polyline points="21 15 16 10 5 21" />
      </svg>
    ),
  },
  {
    href: "/search",
    label: "Search",
    icon: (
      <svg
        width="20"
        height="20"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.5"
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        <circle cx="11" cy="11" r="8" />
        <path d="M21 21l-4.35-4.35" />
      </svg>
    ),
  },
  {
    href: "/timeline",
    label: "Timeline",
    section: "Explore",
    icon: (
      <svg
        width="20"
        height="20"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.5"
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        <line x1="12" y1="20" x2="12" y2="4" />
        <polyline points="6 10 12 4 18 10" />
        <line x1="4" y1="20" x2="20" y2="20" />
      </svg>
    ),
  },
  {
    href: "/map",
    label: "Map",
    icon: (
      <svg
        width="20"
        height="20"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.5"
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        <polygon points="1 6 1 22 8 18 16 22 23 18 23 2 16 6 8 2 1 6" />
        <line x1="8" y1="2" x2="8" y2="18" />
        <line x1="16" y1="6" x2="16" y2="22" />
      </svg>
    ),
  },
  {
    href: "/sources",
    label: "Sources",
    section: "Reference",
    icon: (
      <svg
        width="20"
        height="20"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.5"
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        <path d="M22 19a2 2 0 01-2 2H4a2 2 0 01-2-2V5a2 2 0 012-2h5l2 3h9a2 2 0 012 2z" />
      </svg>
    ),
  },
  {
    href: "/programs",
    label: "Programs",
    icon: (
      <svg
        width="20"
        height="20"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.5"
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        <rect x="2" y="3" width="20" height="14" rx="2" />
        <line x1="8" y1="21" x2="16" y2="21" />
        <line x1="12" y1="17" x2="12" y2="21" />
      </svg>
    ),
  },
  {
    href: "/insights",
    label: "Insights",
    icon: (
      <svg
        width="20"
        height="20"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.5"
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        <path d="M2 3h6a4 4 0 014 4v14a3 3 0 00-3-3H2z" />
        <path d="M22 3h-6a4 4 0 00-4 4v14a3 3 0 013-3h7z" />
      </svg>
    ),
  },
  {
    href: "/about",
    label: "About",
    section: "Info",
    icon: (
      <svg
        width="20"
        height="20"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.5"
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        <circle cx="12" cy="12" r="10" />
        <line x1="12" y1="16" x2="12" y2="12" />
        <line x1="12" y1="8" x2="12.01" y2="8" />
      </svg>
    ),
  },
];

export default function Sidebar() {
  const pathname = usePathname();
  const {
    sidebarOpen,
    sidebarCollapsed,
    toggleSidebar,
    toggleSidebarCollapse,
  } = useAppStore();

  const isActive = (href: string) => {
    if (href === "/") return pathname === "/";
    return pathname.startsWith(href);
  };

  return (
    <>
      {/* Mobile overlay */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 bg-black/60 z-40 md:hidden"
          onClick={toggleSidebar}
        />
      )}

      {/* Sidebar */}
      <aside
        className={`fixed top-0 left-0 h-full z-50 bg-[var(--bg-sidebar)] border-r border-[var(--glass-border)] flex flex-col transition-all duration-300 ${
          sidebarCollapsed
            ? "w-[var(--sidebar-collapsed)]"
            : "w-[var(--sidebar-width)]"
        } ${sidebarOpen ? "translate-x-0" : "-translate-x-full"} md:translate-x-0`}
      >
        {/* Header */}
        <div className="flex items-center gap-3 p-4 border-b border-[var(--glass-border)] min-h-[60px]">
          <Link
            href="/"
            className="w-8 h-8 rounded-lg bg-[var(--accent-teal-dim)] flex items-center justify-center flex-shrink-0 hover:bg-[var(--accent-teal)]/20 transition-colors"
          >
            <svg width="20" height="20" viewBox="0 0 120 120" fill="none">
              <line
                x1="20"
                y1="35"
                x2="100"
                y2="35"
                stroke="var(--accent-teal)"
                strokeWidth="0.5"
                opacity="0.15"
              />
              <line
                x1="20"
                y1="55"
                x2="100"
                y2="55"
                stroke="var(--accent-teal)"
                strokeWidth="0.5"
                opacity="0.15"
              />
              <line
                x1="20"
                y1="75"
                x2="100"
                y2="75"
                stroke="var(--accent-teal)"
                strokeWidth="0.5"
                opacity="0.15"
              />
              <rect
                x="18"
                y="40"
                width="28"
                height="4"
                fill="var(--accent-teal)"
              />
              <rect
                x="30"
                y="40"
                width="4"
                height="36"
                fill="var(--accent-teal)"
              />
              <rect
                x="50"
                y="40"
                width="4"
                height="26"
                fill="var(--accent-teal)"
              />
              <rect
                x="68"
                y="40"
                width="4"
                height="26"
                fill="var(--accent-teal)"
              />
              <path
                d="M50 66 C50 76 54 80 61 80 C68 80 72 76 72 66"
                stroke="var(--accent-teal)"
                strokeWidth="4"
                fill="none"
              />
              <path
                d="M78 76 L88 40 L98 76"
                stroke="var(--accent-teal)"
                strokeWidth="4"
                fill="none"
                strokeLinejoin="miter"
              />
              <line
                x1="81.5"
                y1="64"
                x2="94.5"
                y2="64"
                stroke="var(--accent-teal)"
                strokeWidth="3.5"
              />
              <circle cx="60" cy="92" r="3" fill="var(--accent-teal)" />
            </svg>
          </Link>
          {!sidebarCollapsed && (
            <div className="flex-1 min-w-0">
              <div className="text-sm font-semibold text-[var(--text-heading)] truncate">
                TUA
              </div>
              <div className="text-[10px] text-[var(--text-dim)] uppercase tracking-widest">
                The UAP Archive
              </div>
            </div>
          )}
        </div>

        {/* Navigation */}
        <nav className="flex-1 overflow-y-auto py-2 px-2">
          {navItems.map((item, i) => (
            <div key={item.href}>
              {item.section && !sidebarCollapsed && (
                <div
                  className={`text-[10px] uppercase tracking-widest text-[var(--text-dim)] px-3 ${i > 0 ? "mt-5" : "mt-2"} mb-2 font-medium`}
                >
                  {item.section}
                </div>
              )}
              {item.section && sidebarCollapsed && i > 0 && (
                <div className="my-2 mx-2 border-t border-[var(--glass-border)]" />
              )}
              <Link
                href={item.href}
                onClick={() => sidebarOpen && toggleSidebar()}
                className={`flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm transition-colors relative group ${
                  isActive(item.href)
                    ? "text-[var(--accent-teal)] bg-[var(--accent-teal-dim)]"
                    : "text-[var(--text-secondary)] hover:text-[var(--text-primary)] hover:bg-[var(--glass-bg)]"
                }`}
                title={sidebarCollapsed ? item.label : undefined}
              >
                {isActive(item.href) && (
                  <div className="absolute left-0 top-1/2 -translate-y-1/2 w-[3px] h-5 rounded-r-full bg-[var(--accent-teal)]" />
                )}
                <span className="flex-shrink-0">{item.icon}</span>
                {!sidebarCollapsed && <span>{item.label}</span>}
                {sidebarCollapsed && (
                  <div className="absolute left-full ml-2 px-2 py-1 rounded-md bg-[var(--bg-card)] border border-[var(--glass-border)] text-xs text-[var(--text-primary)] opacity-0 group-hover:opacity-100 pointer-events-none transition-opacity whitespace-nowrap z-50">
                    {item.label}
                  </div>
                )}
              </Link>
            </div>
          ))}
        </nav>

        {/* Footer */}
        <div className="border-t border-[var(--glass-border)] p-3">
          <button
            onClick={toggleSidebarCollapse}
            aria-label={sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
            className="hidden md:flex items-center gap-2 w-full px-3 py-2 rounded-lg text-[var(--text-dim)] hover:text-[var(--text-secondary)] hover:bg-[var(--glass-bg)] transition-colors text-xs"
          >
            <svg
              width="16"
              height="16"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.5"
              strokeLinecap="round"
              strokeLinejoin="round"
              className={`transition-transform ${sidebarCollapsed ? "rotate-180" : ""}`}
            >
              <polyline points="11 17 6 12 11 7" />
              <polyline points="18 17 13 12 18 7" />
            </svg>
            {!sidebarCollapsed && <span>Collapse</span>}
          </button>
          {!sidebarCollapsed && (
            <div className="mt-2 px-3 text-[10px] text-[var(--text-dim)]">
              v0.1.0
            </div>
          )}
        </div>
      </aside>

      {/* Mobile hamburger */}
      <button
        onClick={toggleSidebar}
        aria-label="Toggle navigation menu"
        className="fixed top-4 left-4 z-30 md:hidden p-2 rounded-lg bg-[var(--bg-card)] border border-[var(--glass-border)]"
      >
        <svg
          width="20"
          height="20"
          viewBox="0 0 24 24"
          fill="none"
          stroke="var(--text-primary)"
          strokeWidth="2"
          strokeLinecap="round"
        >
          <line x1="3" y1="6" x2="21" y2="6" />
          <line x1="3" y1="12" x2="21" y2="12" />
          <line x1="3" y1="18" x2="21" y2="18" />
        </svg>
      </button>
    </>
  );
}
