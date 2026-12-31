-- Hybrid retrieval RPC for the official VBPL warehouse.
-- Apply or reapply in the Supabase SQL editor after reviewing changes.
-- Default RRF uses 85% semantic rank and 15% keyword rank. Keyword ranking uses
-- PostgreSQL text search (simple config), not the project's original/BM25 ranker.
-- The returned point_number is derived from content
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
parsed_query AS MATERIALIZED (
    SELECT
        NULLIF(trim(query_text), '') IS NOT NULL AS has_terms,
        CASE WHEN NULLIF(trim(query_text), '') IS NULL THEN ''::TSQUERY
        ELSE to_tsquery(
            'simple',
            coalesce(
                (
                    SELECT string_agg(term, ' | ')
                    FROM unnest(
                        tsvector_to_array(to_tsvector('simple', query_text))
                    ) AS terms(term)
                ),
                ''
            )
        )
        END AS keyword_query
),
semantic_candidates AS MATERIALIZED (
    SELECT
        e.chunk_id,
        (1 - (e.embedding <=> query_embedding))::REAL AS semantic_score
    FROM eligible AS e
    WHERE query_embedding IS NOT NULL
    ORDER BY e.embedding <=> query_embedding, e.chunk_id
    LIMIT 200
),
semantic_ranked AS (
    SELECT
        s.chunk_id,
        s.semantic_score,
        row_number() OVER (ORDER BY s.semantic_score DESC, s.chunk_id) AS semantic_rank
    FROM semantic_candidates AS s
),
keyword_scored AS MATERIALIZED (
    SELECT
        e.chunk_id,
        ts_rank_cd(
            to_tsvector('simple', concat_ws(' ', e.content, e.title, e.so_ky_hieu)),
            pq.keyword_query
        )::REAL AS keyword_score
    FROM parsed_query AS pq
    CROSS JOIN eligible AS e
    WHERE pq.has_terms
),
keyword_candidates AS MATERIALIZED (
    SELECT k.chunk_id, k.keyword_score
    FROM keyword_scored AS k
    WHERE k.keyword_score > 0
    ORDER BY k.keyword_score DESC, k.chunk_id
    LIMIT 200
),
keyword_ranked AS (
    SELECT
        k.chunk_id,
        k.keyword_score,
        row_number() OVER (ORDER BY k.keyword_score DESC, k.chunk_id) AS keyword_rank
    FROM keyword_candidates AS k
),
candidate_ids AS (
    SELECT chunk_id FROM semantic_ranked
    UNION
    SELECT chunk_id FROM keyword_ranked
),
combined AS (
    SELECT
        e.*,
        s.semantic_score,
        k.keyword_score,
        s.semantic_rank,
        k.keyword_rank,
        (
            CASE WHEN s.semantic_rank IS NOT NULL
                 THEN 0.85 / (60.0 + s.semantic_rank)
                 ELSE 0.0
            END
            + CASE WHEN k.keyword_rank IS NOT NULL
                   THEN 0.15 / (60.0 + k.keyword_rank)
                   ELSE 0.0
              END
        )::DOUBLE PRECISION AS combined_score
    FROM candidate_ids AS ids
    JOIN eligible AS e ON e.chunk_id = ids.chunk_id
    LEFT JOIN semantic_ranked AS s ON s.chunk_id = ids.chunk_id
    LEFT JOIN keyword_ranked AS k ON k.chunk_id = ids.chunk_id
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
