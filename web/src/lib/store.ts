import { create } from "zustand";

interface AppState {
  sidebarOpen: boolean;
  sidebarCollapsed: boolean;
  selectedSource: string | null;
  dateRange: [Date | null, Date | null];
  viewMode: "grid" | "list";

  toggleSidebar: () => void;
  toggleSidebarCollapse: () => void;
  setSelectedSource: (source: string | null) => void;
  setDateRange: (range: [Date | null, Date | null]) => void;
  setViewMode: (mode: "grid" | "list") => void;
}

export const useAppStore = create<AppState>((set) => ({
  sidebarOpen: false,
  sidebarCollapsed: false,
  selectedSource: null,
  dateRange: [null, null],
  viewMode: "grid",

  toggleSidebar: () => set((s) => ({ sidebarOpen: !s.sidebarOpen })),
  toggleSidebarCollapse: () =>
    set((s) => ({ sidebarCollapsed: !s.sidebarCollapsed })),
  setSelectedSource: (source) => set({ selectedSource: source }),
  setDateRange: (range) => set({ dateRange: range }),
  setViewMode: (mode) => set({ viewMode: mode }),
}));
