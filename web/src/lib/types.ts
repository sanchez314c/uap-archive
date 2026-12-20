export interface Asset {
  id: string;
  title: string;
  source_slug: string;
  date: string | null;
  type: "document" | "video" | "image" | "audio" | "report";
  classification: string | null;
  page_count: number | null;
  duration: number | null;
  description: string | null;
}

export interface TranscriptSegment {
  id: string;
  start_ms: number;
  end_ms: number;
  text: string;
  confidence: number | null;
}

export interface Video {
  id: string;
  filename: string;
  title: string | null;
  source_slug: string | null;
  date_estimated: string | null;
  duration_seconds: number | null;
  file_size_bytes: number;
  summary: string | null;
  width: number | null;
  height: number | null;
  metadata: Record<string, unknown>;
  transcript: TranscriptSegment[];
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
