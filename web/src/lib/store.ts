import { create } from 'zustand';

interface AppState {
  sidebarOpen: boolean;
  sidebarCollapsed: boolean;
  selectedSource: string | null;
  dateRange: [Date | null, Date | null];
  viewMode: 'grid' | 'list';
  searchTab: 'literal' | 'semantic' | 'ai';

  toggleSidebar: () => void;
  toggleSidebarCollapse: () => void;
  setSidebarOpen: (open: boolean) => void;
  setSelectedSource: (source: string | null) => void;
  setDateRange: (range: [Date | null, Date | null]) => void;
  setViewMode: (mode: 'grid' | 'list') => void;
  setSearchTab: (tab: 'literal' | 'semantic' | 'ai') => void;
}

export const useAppStore = create<AppState>((set) => ({
  sidebarOpen: false,
  sidebarCollapsed: false,
  selectedSource: null,
  dateRange: [null, null],
  viewMode: 'grid',
  searchTab: 'literal',

  toggleSidebar: () => set((s) => ({ sidebarOpen: !s.sidebarOpen })),
  toggleSidebarCollapse: () => set((s) => ({ sidebarCollapsed: !s.sidebarCollapsed })),
  setSidebarOpen: (open) => set({ sidebarOpen: open }),
  setSelectedSource: (source) => set({ selectedSource: source }),
  setDateRange: (range) => set({ dateRange: range }),
  setViewMode: (mode) => set({ viewMode: mode }),
  setSearchTab: (tab) => set({ searchTab: tab }),
}));
