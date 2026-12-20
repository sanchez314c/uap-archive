"use client";

import Sidebar from "@/components/Sidebar";
import { useAppStore } from "@/lib/store";

export default function ClientLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const { sidebarCollapsed } = useAppStore();

  return (
    <div className="flex min-h-screen">
      <Sidebar />
      <main
        className="flex-1 min-h-screen transition-all duration-300 md:ml-[var(--sidebar-width)]"
        style={{
          marginLeft: undefined,
        }}
        data-collapsed={sidebarCollapsed}
      >
        <style jsx>{`
          main[data-collapsed="true"] {
            margin-left: var(--sidebar-collapsed);
          }
          @media (max-width: 767px) {
            main {
              margin-left: 0 !important;
            }
          }
          @media (min-width: 768px) {
            main:not([data-collapsed="true"]) {
              margin-left: var(--sidebar-width);
            }
          }
        `}</style>
        {children}
      </main>
    </div>
  );
}
