-- Draft Supabase schema for the VBPL legal-text warehouse.
-- Review this file with the data design before applying it to any database.
-- Prerequisite: pgvector must be enabled (see database/01_extensions.sql).
-- This script creates schema objects only; it does not load or modify data.

-- The vbpl.vn ID is the stable document key. Document numbers are not unique.
CREATE TABLE IF NOT EXISTS public.vbpl_documents (
    vbpl_id TEXT PRIMARY KEY,
    so_ky_hieu TEXT,
    title TEXT NOT NULL,
    doc_type TEXT,
    issuing_agency TEXT,
    domain TEXT NOT NULL CHECK (domain IN ('legal', 'internal_policy')),
    domain_label TEXT,
    nhan_phu TEXT,
    ngay_ban_hanh DATE,
    ngay_co_hieu_luc DATE,
    tinh_trang_hieu_luc TEXT,
    source_url TEXT,
    scope_status TEXT NOT NULL CHECK (
        scope_status IN ('in_scope', 'out_of_scope', 'duplicate')
    ),
    canonical_vbpl_id TEXT REFERENCES public.vbpl_documents(vbpl_id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CHECK (
        (scope_status = 'duplicate' AND canonical_vbpl_id IS NOT NULL)
        OR (scope_status <> 'duplicate' AND canonical_vbpl_id IS NULL)
    ),
    CHECK (canonical_vbpl_id IS NULL OR canonical_vbpl_id <> vbpl_id)
);

-- Each crawl/extraction is a separate immutable-by-convention version.
-- normalized_sha256 is the change key for deciding whether text needs reprocessing.
CREATE TABLE IF NOT EXISTS public.vbpl_document_versions (
    version_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    vbpl_id TEXT NOT NULL REFERENCES public.vbpl_documents(vbpl_id),
    version_number INTEGER NOT NULL CHECK (version_number > 0),
    crawled_at TIMESTAMPTZ NOT NULL,
    source_manifest_path TEXT,
    scope_status TEXT NOT NULL CHECK (
        scope_status IN ('in_scope', 'out_of_scope', 'duplicate')
    ),
    crawl_status TEXT NOT NULL CHECK (
        crawl_status IN ('not_started', 'crawled', 'ocr_pending', 'empty_source', 'failed')
    ),
    review_status TEXT NOT NULL CHECK (
        review_status IN ('pending_review', 'ocr_unverified', 'verified', 'quarantined')
    ),
    hash_match BOOLEAN NOT NULL DEFAULT FALSE,
    structure_ok BOOLEAN NOT NULL DEFAULT FALSE,
    structure_exception_approved BOOLEAN NOT NULL DEFAULT FALSE,
    structure_exception_reason TEXT,
    structure_exception_approved_by TEXT,
    structure_exception_approved_at TIMESTAMPTZ,
    index_eligible BOOLEAN GENERATED ALWAYS AS (
        scope_status = 'in_scope'
        AND crawl_status = 'crawled'
        AND review_status = 'verified'
        AND hash_match
        AND (
            structure_ok
            OR (
                structure_exception_approved
                AND NULLIF(BTRIM(structure_exception_reason), '') IS NOT NULL
                AND NULLIF(BTRIM(structure_exception_approved_by), '') IS NOT NULL
                AND structure_exception_approved_at IS NOT NULL
            )
        )
    ) STORED,
    extracted_text TEXT,
    normalized_text TEXT,
    raw_sha256 TEXT CHECK (raw_sha256 IS NULL OR raw_sha256 ~ '^[0-9a-f]{64}$'),
    extracted_sha256 TEXT CHECK (extracted_sha256 IS NULL OR extracted_sha256 ~ '^[0-9a-f]{64}$'),
    normalized_sha256 TEXT CHECK (normalized_sha256 IS NULL OR normalized_sha256 ~ '^[0-9a-f]{64}$'),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (vbpl_id, version_number),
    UNIQUE (version_id, vbpl_id),
    CHECK (
        review_status <> 'verified'
        OR (
            scope_status = 'in_scope'
            AND crawl_status = 'crawled'
            AND hash_match
            AND (
                structure_ok
                OR (
                    structure_exception_approved
                    AND NULLIF(BTRIM(structure_exception_reason), '') IS NOT NULL
                    AND NULLIF(BTRIM(structure_exception_approved_by), '') IS NOT NULL
                    AND structure_exception_approved_at IS NOT NULL
                )
            )
        )
    ),
    CHECK (
        (structure_exception_approved
            AND NULLIF(BTRIM(structure_exception_reason), '') IS NOT NULL
            AND NULLIF(BTRIM(structure_exception_approved_by), '') IS NOT NULL
            AND structure_exception_approved_at IS NOT NULL)
        OR
        (NOT structure_exception_approved
            AND structure_exception_reason IS NULL
            AND structure_exception_approved_by IS NULL
            AND structure_exception_approved_at IS NULL)
    )
);

-- Chunks belong to one version and one document. Embeddings are intentionally NULL
-- until a later, separately approved embedding-generation step.
CREATE TABLE IF NOT EXISTS public.vbpl_document_chunks (
    chunk_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    vbpl_id TEXT NOT NULL,
    version_id UUID NOT NULL,
    chunk_index INTEGER NOT NULL CHECK (chunk_index >= 0),
    heading_path JSONB NOT NULL DEFAULT '[]'::jsonb,
    article_number TEXT,
    clause_number TEXT,
    source_start_char INTEGER NOT NULL CHECK (source_start_char >= 0),
    source_end_char INTEGER NOT NULL CHECK (source_end_char > source_start_char),
    source_document_url TEXT NOT NULL,
    content TEXT NOT NULL,
    content_sha256 TEXT NOT NULL CHECK (content_sha256 ~ '^[0-9a-f]{64}$'),
    embedding VECTOR(1024),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    FOREIGN KEY (version_id, vbpl_id)
        REFERENCES public.vbpl_document_versions(version_id, vbpl_id),
    UNIQUE (version_id, chunk_index)
);

CREATE INDEX IF NOT EXISTS idx_vbpl_versions_document_time
    ON public.vbpl_document_versions(vbpl_id, crawled_at DESC);
CREATE INDEX IF NOT EXISTS idx_vbpl_versions_processing
    ON public.vbpl_document_versions(index_eligible, normalized_sha256);
CREATE INDEX IF NOT EXISTS idx_vbpl_chunks_document_version
    ON public.vbpl_document_chunks(vbpl_id, version_id, chunk_index);

-- Supabase public-schema tables default to deny for anon/authenticated clients
-- until the team defines explicit RLS policies. service_role access is unaffected.
ALTER TABLE public.vbpl_documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.vbpl_document_versions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.vbpl_document_chunks ENABLE ROW LEVEL SECURITY;
