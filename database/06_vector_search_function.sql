-- =========================================================================
-- 06_vector_search_function.sql
-- Stored Function: Tìm kiếm Vector tương đồng với pgvector qua Cosine Distance
-- =========================================================================

CREATE OR REPLACE FUNCTION public.match_document_chunks (
    query_embedding vector(1024),
    match_threshold float DEFAULT 0.3,
    match_count int DEFAULT 5,
    filter_domain varchar DEFAULT NULL,
    filter_status varchar DEFAULT NULL
)
RETURNS TABLE (
    id varchar,
    doc_id varchar,
    domain varchar,
    article_number varchar,
    article_title text,
    content text,
    metadata jsonb,
    similarity float
)
LANGUAGE plpgsql
AS $$
BEGIN
    RETURN QUERY
    SELECT
        dc.id,
        dc.doc_id,
        dc.domain,
        dc.article_number,
        dc.article_title,
        dc.content,
        dc.metadata,
        1 - (dc.embedding <=> query_embedding) AS similarity
    FROM public.document_chunks dc
    WHERE 
        (filter_domain IS NULL OR filter_domain = 'all' OR dc.domain = filter_domain)
        AND (filter_status IS NULL OR (dc.metadata->>'status') ILIKE '%' || filter_status || '%')
        AND (1 - (dc.embedding <=> query_embedding)) >= match_threshold
    ORDER BY dc.embedding <=> query_embedding
    LIMIT match_count;
END;
$$;
