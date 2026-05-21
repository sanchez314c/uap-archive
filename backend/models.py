"""Pydantic v2 models for all API responses."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, Field


# -- Pagination --

class PaginatedResponse(BaseModel):
    """Base for all paginated responses."""
    total: int
    page: int
    per_page: int
    pages: int


# -- Health --

class HealthResponse(BaseModel):
    status: str
    db: str
    qdrant: str


# -- Stats --

class StatsResponse(BaseModel):
    total_assets: int
    total_pdfs: int
    total_videos: int
    total_images: int
    total_sightings: int
    total_sources: int
    total_chunks: int
    total_entities: int
    total_programs: int
    date_range_start: date | None = None
    date_range_end: date | None = None
    storage_bytes: int = 0
    asset_types: dict[str, int] = Field(default_factory=dict)


# -- Asset --

class AssetBrief(BaseModel):
    id: uuid.UUID
    filename: str
    title: str | None = None
    asset_type: str
    doc_type: str | None = None
    source_slug: str | None = None
    date_estimated: date | None = None
    date_precision: str = "unknown"
    file_size_bytes: int
    page_count: int | None = None
    duration_seconds: int | None = None
    classification: str | None = None
    processing_status: str = "pending"
    summary: str | None = None
    created_at: datetime | None = None


class AssetDetail(AssetBrief):
    original_path: str
    canonical_path: str | None = None
    file_sha256: str
    source_id: uuid.UUID | None = None
    width: int | None = None
    height: int | None = None
    ocr_status: str = "pending"
    metadata: dict[str, Any] = Field(default_factory=dict)
    updated_at: datetime | None = None
    chunks: list[ChunkBrief] = Field(default_factory=list)
    entities: list[EntityBrief] = Field(default_factory=list)


class AssetListResponse(PaginatedResponse):
    items: list[AssetBrief]


# -- Chunk --

class ChunkBrief(BaseModel):
    id: uuid.UUID
    asset_id: uuid.UUID | None = None
    chunk_index: int
    text: str
    page_number: int | None = None
    token_count: int | None = None


# -- Search --

class SearchChunkResult(BaseModel):
    chunk_id: uuid.UUID | None = None
    asset_id: uuid.UUID | None = None
    asset_title: str | None = None
    asset_type: str | None = None
    source_slug: str | None = None
    page_number: int | None = None
    text: str
    rank: float = 0.0
    score: float = 0.0


class SearchResponse(BaseModel):
    results: list[SearchChunkResult]
    total: int
    mode: str
    query: str


# -- Source --

class SourceBrief(BaseModel):
    id: uuid.UUID
    slug: str
    name: str
    country: str | None = None
    url: str | None = None
    description: str | None = None
    document_count: int = 0


class SourceDetail(SourceBrief):
    assets: AssetListResponse | None = None


class SourceListResponse(BaseModel):
    sources: list[SourceBrief]
    total: int


# -- Video --

class VideoBrief(BaseModel):
    id: uuid.UUID
    filename: str
    title: str | None = None
    source_slug: str | None = None
    date_estimated: date | None = None
    duration_seconds: int | None = None
    file_size_bytes: int
    summary: str | None = None


class TranscriptSegment(BaseModel):
    id: uuid.UUID
    start_ms: int
    end_ms: int
    text: str
    confidence: float | None = None


class VideoDetail(VideoBrief):
    original_path: str
    width: int | None = None
    height: int | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    transcript: list[TranscriptSegment] = Field(default_factory=list)


class VideoListResponse(PaginatedResponse):
    items: list[VideoBrief]


# -- Timeline --

class TimelineEvent(BaseModel):
    id: uuid.UUID
    event_date: date
    event_type: str  # "asset" or "program_start" or "program_end"
    title: str | None = None
    description: str | None = None
    source_slug: str | None = None
    linked_asset_id: uuid.UUID | None = None
    linked_program_slug: str | None = None


class TimelineResponse(PaginatedResponse):
    events: list[TimelineEvent]


# -- Sighting --

class SightingBrief(BaseModel):
    id: uuid.UUID
    source: str
    date_occurred: date | None = None
    city: str | None = None
    state: str | None = None
    country: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    shape: str | None = None
    duration_text: str | None = None
    summary: str | None = None
    classification: str | None = None


class SightingListResponse(PaginatedResponse):
    items: list[SightingBrief]


class HeatmapPoint(BaseModel):
    lat: float
    lng: float
    count: int


class HeatmapResponse(BaseModel):
    points: list[HeatmapPoint]
    total_sightings: int


class ShapeCount(BaseModel):
    shape: str
    count: int


class ShapeListResponse(BaseModel):
    shapes: list[ShapeCount]
    total: int


# -- Program --

class ProgramBrief(BaseModel):
    id: uuid.UUID
    slug: str
    name: str
    full_name: str | None = None
    agency: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    status: str = "unknown"


class ProgramDetail(ProgramBrief):
    successor_id: uuid.UUID | None = None
    description: str | None = None
    key_personnel: list[str] = Field(default_factory=list)
    budget: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    linked_assets: list[AssetBrief] = Field(default_factory=list)


class ProgramListResponse(BaseModel):
    programs: list[ProgramBrief]
    total: int


# -- Entity --

class EntityBrief(BaseModel):
    id: uuid.UUID
    name: str
    canonical_name: str | None = None
    entity_type: str
    description: str | None = None


class EntityDetail(EntityBrief):
    aliases: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    mentions: list[EntityMention] = Field(default_factory=list)
    related_entities: list[EntityBrief] = Field(default_factory=list)


class EntityMention(BaseModel):
    id: uuid.UUID
    asset_id: uuid.UUID
    asset_title: str | None = None
    page_number: int | None = None
    confidence: float = 1.0


class EntityListResponse(PaginatedResponse):
    items: list[EntityBrief]


# -- NARA --

class NaraSeriesBrief(BaseModel):
    nara_series: str
    entry_count: int


class NaraSeriesListResponse(BaseModel):
    series: list[NaraSeriesBrief]
    total: int


class NaraZipEntry(BaseModel):
    id: uuid.UUID
    zip_path: str
    entry_path: str
    compressed_size: int | None = None
    uncompressed_size: int | None = None
    file_type: str | None = None
    nara_series: str | None = None


class NaraEntryListResponse(PaginatedResponse):
    items: list[NaraZipEntry]


# -- Insight --

class InsightBrief(BaseModel):
    id: uuid.UUID
    insight_type: str
    title: str
    confidence: float | None = None
    created_at: datetime | None = None


class InsightDetail(InsightBrief):
    content: str
    related_asset_ids: list[uuid.UUID] = Field(default_factory=list)
    related_entity_ids: list[uuid.UUID] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class InsightListResponse(BaseModel):
    insights: list[InsightBrief]
    total: int


# -- Ask (AI Agent) --

class AskRequest(BaseModel):
    question: str


class AskChunk(BaseModel):
    type: str  # "token", "source", "done", "error"
    content: str = ""
    metadata: dict[str, Any] = Field(default_factory=dict)


# Resolve forward references
AssetDetail.model_rebuild()
EntityDetail.model_rebuild()
