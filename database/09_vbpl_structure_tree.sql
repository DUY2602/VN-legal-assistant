-- Draft Supabase schema extension for VBPL structure tree, verbatim evidence spans,
-- and private raw-storage metadata (GraphRAG Stage 1).
-- Review this file before applying manually in the Supabase SQL editor.
-- Prerequisite: database/07_vbpl_warehouse_tables.sql must already be applied.
-- This script creates schema/bucket metadata objects only; it does not upload files or modify data.

-- ============================================================================
-- 1. Hierarchical Structure Tree Nodes
-- ============================================================================
-- Represents the deterministic legal document containment tree:
--   document -> chapter -> section -> article -> clause -> point
-- plus separate flagging for appendices/forms (appendix_form) and
-- non-Article documents/sections (non_article_section).
-- Idempotent incremental upserts are keyed by (vbpl_id, normalized_sha256, node_key).
CREATE TABLE IF NOT EXISTS public.vbpl_structure_nodes (
    node_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    vbpl_id TEXT NOT NULL,
    version_id UUID NOT NULL,
    normalized_sha256 TEXT NOT NULL CHECK (normalized_sha256 ~ '^[0-9a-f]{64}$'),
    node_key TEXT NOT NULL,
    node_type TEXT NOT NULL CHECK (
        node_type IN (
            'document',
            'chapter',
            'section',
            'article',
            'clause',
            'point',
            'appendix_form',
            'non_article_section'
        )
    ),
    parent_node_id UUID REFERENCES public.vbpl_structure_nodes(node_id) ON DELETE CASCADE,
    path TEXT NOT NULL,
    depth INTEGER NOT NULL CHECK (depth >= 0),
    order_index INTEGER NOT NULL CHECK (order_index >= 0),
    label TEXT,
    title TEXT,
    article_number TEXT,
    clause_number TEXT,
    point_number TEXT,
    is_appendix_or_form BOOLEAN NOT NULL DEFAULT FALSE,
    is_non_article BOOLEAN NOT NULL DEFAULT FALSE,
    span_start_char INTEGER CHECK (span_start_char IS NULL OR span_start_char >= 0),
    span_end_char INTEGER CHECK (
        span_end_char IS NULL
        OR (span_start_char IS NOT NULL AND span_end_char > span_start_char)
    ),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    FOREIGN KEY (version_id, vbpl_id)
        REFERENCES public.vbpl_document_versions(version_id, vbpl_id) ON DELETE CASCADE,
    UNIQUE (vbpl_id, normalized_sha256, node_key),
    UNIQUE (version_id, node_key),
    CHECK (
        (node_type = 'document' AND parent_node_id IS NULL AND depth = 0)
        OR (node_type <> 'document' AND parent_node_id IS NOT NULL AND depth > 0)
    ),
    CHECK (node_type <> 'appendix_form' OR is_appendix_or_form IS TRUE),
    CHECK (node_type <> 'non_article_section' OR is_non_article IS TRUE)
);

CREATE INDEX IF NOT EXISTS idx_vbpl_structure_nodes_version_order
    ON public.vbpl_structure_nodes(vbpl_id, version_id, order_index);
CREATE INDEX IF NOT EXISTS idx_vbpl_structure_nodes_parent
    ON public.vbpl_structure_nodes(parent_node_id, order_index);
CREATE INDEX IF NOT EXISTS idx_vbpl_structure_nodes_hash_type
    ON public.vbpl_structure_nodes(vbpl_id, normalized_sha256, node_type);
CREATE INDEX IF NOT EXISTS idx_vbpl_structure_nodes_path
    ON public.vbpl_structure_nodes(vbpl_id, path);

-- ============================================================================
-- 2. Chunk-to-Node Binding & Verbatim Evidence Span
-- ============================================================================
-- Optional nullable columns on vbpl_document_chunks for direct joins.
ALTER TABLE public.vbpl_document_chunks
    ADD COLUMN IF NOT EXISTS structure_node_id UUID
        REFERENCES public.vbpl_structure_nodes(node_id) ON DELETE SET NULL,
    ADD COLUMN IF NOT EXISTS point_number TEXT;

-- Dedicated verbatim evidence span table linking each chunk to its tree node
-- and exact character offsets in normalized.txt.
-- Idempotent incremental upserts are keyed by (vbpl_id, normalized_sha256, chunk_index).
CREATE TABLE IF NOT EXISTS public.vbpl_chunk_evidence (
    evidence_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    chunk_id UUID UNIQUE REFERENCES public.vbpl_document_chunks(chunk_id) ON DELETE CASCADE,
    vbpl_id TEXT NOT NULL,
    version_id UUID NOT NULL,
    normalized_sha256 TEXT NOT NULL CHECK (normalized_sha256 ~ '^[0-9a-f]{64}$'),
    chunk_index INTEGER NOT NULL CHECK (chunk_index >= 0),
    node_id UUID NOT NULL REFERENCES public.vbpl_structure_nodes(node_id) ON DELETE CASCADE,
    evidence_start INTEGER CHECK (evidence_start IS NULL OR evidence_start >= 0),
    evidence_end INTEGER CHECK (
        evidence_end IS NULL
        OR (evidence_start IS NOT NULL AND evidence_end > evidence_start)
    ),
    evidence_sha256 TEXT CHECK (evidence_sha256 IS NULL OR evidence_sha256 ~ '^[0-9a-f]{64}$'),
    match_status TEXT NOT NULL CHECK (
        match_status IN (
            'exact',
            'header_stripped_exact',
            'normalized_ws',
            'mismatch',
            'unmatched'
        )
    ),
    match_notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    FOREIGN KEY (version_id, vbpl_id)
        REFERENCES public.vbpl_document_versions(version_id, vbpl_id) ON DELETE CASCADE,
    UNIQUE (vbpl_id, normalized_sha256, chunk_index),
    CHECK (
        match_status IN ('mismatch', 'unmatched')
        OR (
            evidence_start IS NOT NULL
            AND evidence_end IS NOT NULL
            AND evidence_sha256 IS NOT NULL
        )
    )
);

CREATE INDEX IF NOT EXISTS idx_vbpl_chunk_evidence_node
    ON public.vbpl_chunk_evidence(node_id, chunk_index);
CREATE INDEX IF NOT EXISTS idx_vbpl_chunk_evidence_status
    ON public.vbpl_chunk_evidence(match_status, vbpl_id);

-- ============================================================================
-- 3. Private Raw-Storage Metadata Layer
-- ============================================================================
-- Private Supabase Storage bucket (server-side service_role read only; no public URLs).
INSERT INTO storage.buckets (id, name, public)
VALUES ('vbpl-raw-archive', 'vbpl-raw-archive', FALSE)
ON CONFLICT (id) DO NOTHING;

-- Metadata catalog for original raw files (html/pdf/doc/docx) and normalized full text
-- stored in the private bucket. Source URLs are retained for provenance only.
CREATE TABLE IF NOT EXISTS public.vbpl_raw_storage_objects (
    object_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    vbpl_id TEXT NOT NULL,
    version_id UUID NOT NULL,
    asset_kind TEXT NOT NULL CHECK (
        asset_kind IN ('raw_original', 'extracted_text', 'normalized_text', 'manifest_json')
    ),
    bucket_id TEXT NOT NULL DEFAULT 'vbpl-raw-archive',
    object_path TEXT NOT NULL,
    original_filename TEXT,
    file_format TEXT,
    content_type TEXT,
    size_bytes BIGINT NOT NULL CHECK (size_bytes >= 0),
    sha256 TEXT NOT NULL CHECK (sha256 ~ '^[0-9a-f]{64}$'),
    crawled_at TIMESTAMPTZ NOT NULL,
    source_url TEXT,
    upload_status TEXT NOT NULL DEFAULT 'pending_upload' CHECK (
        upload_status IN ('pending_upload', 'uploaded', 'verified', 'failed')
    ),
    uploaded_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    FOREIGN KEY (version_id, vbpl_id)
        REFERENCES public.vbpl_document_versions(version_id, vbpl_id) ON DELETE CASCADE,
    UNIQUE (bucket_id, object_path),
    UNIQUE (vbpl_id, version_id, asset_kind, sha256)
);

CREATE INDEX IF NOT EXISTS idx_vbpl_raw_storage_doc_version
    ON public.vbpl_raw_storage_objects(vbpl_id, version_id, asset_kind);
CREATE INDEX IF NOT EXISTS idx_vbpl_raw_storage_status
    ON public.vbpl_raw_storage_objects(upload_status);

-- ============================================================================
-- 4. Row-Level Security (Default Deny for anon/authenticated)
-- ============================================================================
-- service_role retains full access; no public or anon policies are granted.
ALTER TABLE public.vbpl_structure_nodes ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.vbpl_chunk_evidence ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.vbpl_raw_storage_objects ENABLE ROW LEVEL SECURITY;
