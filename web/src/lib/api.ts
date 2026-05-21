import type {
  Asset,
  Source,
  Video,
  Sighting,
  Program,
  SearchResult,
  AIAnswer,
  TimelineEvent,
  PaginatedResponse,
  StatsResponse,
} from './types';

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:47143/api';

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
    this.name = 'ApiError';
  }
}

export async function fetcher<T>(url: string): Promise<T> {
  const res = await fetch(url);
  if (!res.ok) {
    throw new ApiError(`API error: ${res.statusText}`, res.status);
  }
  return res.json();
}

export function apiUrl(path: string, params?: Record<string, string | number | boolean | null | undefined>): string {
  const url = new URL(path, API_URL.endsWith('/') ? API_URL : API_URL + '/');
  if (params) {
    Object.entries(params).forEach(([k, v]) => {
      if (v !== null && v !== undefined && v !== '') {
        url.searchParams.set(k, String(v));
      }
    });
  }
  return url.toString();
}

// Asset endpoints
export const getAssets = (page = 1, pageSize = 20, filters?: Record<string, string>) =>
  apiUrl('browse', { page, per_page: pageSize, ...filters });

export const getAsset = (id: string) => apiUrl(`docs/${id}`);

// Source endpoints
export const getSources = () => apiUrl('sources');
export const getSource = (slug: string) => apiUrl(`sources/${slug}`);

// Video endpoints
export const getVideos = (page = 1, pageSize = 20) =>
  apiUrl('videos', { page, page_size: pageSize });
export const getVideo = (id: string) => apiUrl(`videos/${id}`);

// Search endpoints
export const searchLiteral = (query: string, page = 1) =>
  apiUrl('search', { q: query, mode: 'literal', page });
export const searchSemantic = (query: string, page = 1) =>
  apiUrl('search', { q: query, mode: 'semantic', page });
export const askAI = (query: string) =>
  apiUrl('ask', { q: query });

// Timeline endpoints
export const getTimeline = () => apiUrl('timeline');

// Sighting endpoints
export const getSightings = (params?: Record<string, string>) =>
  apiUrl('sightings', params);

// Program endpoints
export const getPrograms = () => apiUrl('programs');
export const getProgram = (id: string) => apiUrl(`programs/${id}`);

// Stats
export const getStats = () => apiUrl('stats');

// Type exports for SWR usage
export type {
  Asset,
  Source,
  Video,
  Sighting,
  Program,
  SearchResult,
  AIAnswer,
  TimelineEvent,
  PaginatedResponse,
  StatsResponse,
};
