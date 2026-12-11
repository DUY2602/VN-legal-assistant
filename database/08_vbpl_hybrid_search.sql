-- Hybrid retrieval RPC for the official VBPL warehouse.
-- Apply once in the Supabase SQL editor or with an authorized database migration.
-- Keyword ranking uses PostgreSQL text search (simple config), not the project's
-- original/BM25 keyword ranker. The returned point_number is derived from content
-- because the current chunk table has no dedicated point_number column.

CREATE OR REPLACE FUNCTION public.search_vbpl_chunks (
    query_embedding vector(1024),
    query_text TEXT,
    match_count INTEGER DEFAULT 5,
    filter_label TEXT DEFAULT NULL,
    filter_domain TEXT DEFAULT NULL,
    filter_effective_status TEXT DEFAULT NULL
)
RETURNS TABLE (
    chunk_id UUID,
    vbpl_id TEXT,
    so_ky_hieu TEXT,
    title TEXT,
    domain TEXT,
    domain_label TEXT,
    tinh_trang_hieu_luc TEXT,
    heading_path JSONB,
    article_number TEXT,
    clause_number TEXT,
    point_number TEXT,
    content TEXT,
    source_document_url TEXT,
    semantic_score REAL,
    keyword_score REAL,
    semantic_rank BIGINT,
    keyword_rank BIGINT,
    combined_score DOUBLE PRECISION
)
LANGUAGE sql
STABLE
SECURITY INVOKER
SET search_path = public, extensions
AS $function$
WITH latest_versions AS MATERIALIZED (
    SELECT DISTINCT ON (v0.vbpl_id)
        v0.vbpl_id,
        v0.version_id,
        v0.index_eligible
    FROM public.vbpl_document_versions AS v0
    ORDER BY v0.vbpl_id, v0.version_number DESC, v0.crawled_at DESC, v0.created_at DESC
),
eligible AS MATERIALIZED (
    SELECT
        c.chunk_id,
        c.vbpl_id,
        c.version_id,
        c.heading_path,
        c.article_number,
        c.clause_number,
        c.content,
        c.source_document_url,
        c.embedding,
        d.so_ky_hieu,
        d.title,
        d.domain,
        d.domain_label,
        d.tinh_trang_hieu_luc
    FROM public.vbpl_document_chunks AS c
    JOIN public.vbpl_document_versions AS v
      ON v.version_id = c.version_id
     AND v.vbpl_id = c.vbpl_id
    JOIN latest_versions AS lv
      ON lv.version_id = v.version_id
     AND lv.vbpl_id = v.vbpl_id
    JOIN public.vbpl_documents AS d
      ON d.vbpl_id = c.vbpl_id
    WHERE lv.index_eligible IS TRUE
      AND d.scope_status = 'in_scope'
      AND c.embedding IS NOT NULL
      AND (filter_label IS NULL OR d.domain_label = filter_label)
      AND (filter_domain IS NULL OR d.domain = filter_domain)
      AND (filter_effective_status IS NULL
           OR d.tinh_trang_hieu_luc ILIKE filter_effective_status)
),
scored AS (
    SELECT
        e.*,
        CASE WHEN query_embedding IS NOT NULL
             THEN (1 - (e.embedding <=> query_embedding))::REAL
        END AS semantic_score,
        ts_rank_cd(
            to_tsvector(
                'simple',
                concat_ws(' ', e.content, e.title, e.so_ky_hieu)
            ),
            coalesce(q.keyword_query, ''::TSQUERY)
        )::REAL AS keyword_score
    FROM eligible AS e
    CROSS JOIN LATERAL (
        SELECT to_tsquery(
            'simple',
            coalesce(
                (
                    SELECT string_agg(term, ' | ')
                    FROM unnest(
                        tsvector_to_array(to_tsvector('simple', coalesce(query_text, '')))
                    ) AS terms(term)
                ),
                ''
            )
        ) AS keyword_query
    ) AS q
),
ranked AS (
    SELECT
        s.*,
        CASE WHEN query_embedding IS NOT NULL THEN
            row_number() OVER (
                ORDER BY s.semantic_score DESC, s.chunk_id
            )
        END AS semantic_rank,
        CASE WHEN s.keyword_score > 0 THEN
            row_number() OVER (
                ORDER BY s.keyword_score DESC, s.semantic_score DESC, s.chunk_id
            )
        END AS keyword_rank
    FROM scored AS s
),
combined AS (
    SELECT
        r.*,
        (
            CASE WHEN r.semantic_rank IS NOT NULL
                 THEN 0.70 / (60.0 + r.semantic_rank)
                 ELSE 0.0
            END
            + CASE WHEN r.keyword_rank IS NOT NULL
                   THEN 0.30 / (60.0 + r.keyword_rank)
                   ELSE 0.0
              END
        )::DOUBLE PRECISION AS combined_score
    FROM ranked AS r
),
provision_ranked AS (
    SELECT
        c.*,
        CASE WHEN c.article_number IS NOT NULL THEN
            row_number() OVER (
                PARTITION BY c.vbpl_id, c.article_number, coalesce(c.clause_number, '')
                ORDER BY c.combined_score DESC, c.semantic_score DESC, c.chunk_id
            )
        ELSE 1 END AS same_provision_rank
    FROM combined AS c
)
SELECT
    c.chunk_id,
    c.vbpl_id,
    c.so_ky_hieu,
    c.title,
    c.domain,
    c.domain_label,
    c.tinh_trang_hieu_luc,
    c.heading_path,
    c.article_number,
    c.clause_number,
    substring(c.content FROM '(?im)^[[:space:]]*([a-zđ])[.)][[:space:]]') AS point_number,
    c.content,
    c.source_document_url,
    c.semantic_score,
    c.keyword_score,
    c.semantic_rank,
    c.keyword_rank,
    c.combined_score
FROM provision_ranked AS c
WHERE c.article_number IS NULL OR c.same_provision_rank = 1
ORDER BY c.combined_score DESC, c.semantic_score DESC, c.chunk_id
LIMIT least(greatest(coalesce(match_count, 5), 1), 100);
$function$;

REVOKE ALL ON FUNCTION public.search_vbpl_chunks(
    vector(1024), TEXT, INTEGER, TEXT, TEXT, TEXT
) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.search_vbpl_chunks(
    vector(1024), TEXT, INTEGER, TEXT, TEXT, TEXT
) TO service_role;
