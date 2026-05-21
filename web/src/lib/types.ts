export interface Asset {
  id: string;
  title: string;
  source: string;
  source_slug: string;
  date: string | null;
  type: 'document' | 'video' | 'image' | 'audio' | 'report';
  classification: string | null;
  page_count: number | null;
  duration: number | null;
  description: string | null;
  sha256: string | null;
  file_url: string | null;
  thumbnail_url: string | null;
  created_at: string;
  updated_at: string;
}

export interface Source {
  slug: string;
  name: string;
  country: string;
  country_flag: string;
  description: string;
  document_count: number;
  category: 'us_government' | 'international' | 'academic' | 'archive';
  url: string | null;
}

export interface Video {
  id: string;
  title: string;
  source: string;
  source_slug: string;
  date: string | null;
  duration: number;
  resolution: string | null;
  description: string | null;
  file_url: string;
  poster_url: string | null;
  transcript: TranscriptSegment[] | null;
  metadata: Record<string, string>;
  related_video_ids: string[];
}

export interface TranscriptSegment {
  start: number;
  end: number;
  text: string;
  speaker: string | null;
}

export interface Sighting {
  id: string;
  date: string;
  location: string;
  lat: number;
  lng: number;
  shape: string | null;
  duration_seconds: number | null;
  description: string;
  source: string;
}

export interface Program {
  id: string;
  name: string;
  agency: string;
  start_year: number;
  end_year: number | null;
  status: 'active' | 'concluded' | 'classified';
  description: string;
  successor_id: string | null;
  predecessor_id: string | null;
  document_ids: string[];
}

export interface SearchResult {
  asset_id: string;
  title: string;
  source: string;
  source_slug: string;
  chunk_text: string;
  page_number: number | null;
  score: number;
  highlights: string[];
}

export interface AIAnswer {
  answer: string;
  citations: Citation[];
  model: string;
}

export interface Citation {
  asset_id: string;
  title: string;
  page: number | null;
  quote: string;
}

export interface TimelineEvent {
  id: string;
  year: number;
  month: number | null;
  day: number | null;
  title: string;
  description: string;
  category: string;
  document_ids: string[];
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export interface StatsResponse {
  total_assets: number;
  total_pdfs: number;
  total_videos: number;
  total_images: number;
  total_sightings: number;
  total_sources: number;
  total_chunks: number;
  total_entities: number;
  total_programs: number;
  date_range_start: string | null;
  date_range_end: string | null;
  storage_bytes: number;
  asset_types: Record<string, number>;
}

export interface InsightCard {
  id: string;
  type: 'pattern' | 'contradiction' | 'geographic_cluster' | 'timeline_anomaly';
  title: string;
  summary: string;
  confidence: number;
  related_asset_ids: string[];
}
