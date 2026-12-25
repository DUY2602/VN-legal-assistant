# Supabase VBPL warehouse schema draft

Status: review only. `database/07_vbpl_warehouse_tables.sql` has not been run against Supabase or any database.

The draft defines three related tables:

| Table | Purpose | Primary key | Main relationship / controls |
|---|---|---|---|
| `public.vbpl_documents` | One registry row per VBPL ID | `vbpl_id` | `nhan_phu`, `ngay_ban_hanh`, `ngay_co_hieu_luc`, `tinh_trang_hieu_luc`, `domain`; canonical duplicate mapping |
| `public.vbpl_document_versions` | Append-only-by-convention crawl/text versions | `version_id` | `vbpl_id` references the document; review/hash/structure statuses, exception approval log, raw/extracted/normalized hashes |
| `public.vbpl_document_chunks` | Split text linked to its source version | `chunk_id` | Composite foreign key `(version_id, vbpl_id)`; `clause_number`, character offsets, citation URL, content SHA-256, nullable `VECTOR(1024)` |

`index_eligible` is derived from scope, crawl, review, and hash statuses. A verified version is eligible when the hash matches and either structure validation passes or a structure exception is explicitly approved with a non-empty reason, approver, and approval timestamp. It remains false for pending OCR, empty source, failed, quarantined, duplicate and out-of-scope records. The normalized SHA-256 supports change detection; per-chunk SHA-256 supports skipping unchanged chunk content. No embeddings or data rows are created by this DDL.

The structure exception is version-specific and records `structure_exception_approved`, `structure_exception_reason`, `structure_exception_approved_by`, and `structure_exception_approved_at`. Thus the nine manually approved structural exceptions can pass the eligibility predicate when their approval details are populated; they do not bypass hash, scope, crawl, or review requirements.

Added document metadata: secondary label, issue/effective dates, legal/effect status, and `domain` (`legal` or `internal_policy`). Added chunk citation data: clause number, start/end character offsets, and a URL to open the complete source document. Offsets are defined as zero-based, half-open character positions `[source_start_char, source_end_char)` in the exact version's normalized full text.

## Decisions the team still needs to confirm

- The referenced design attachment was not present among the repository files available for this change. This draft therefore follows the request and `docs/CRAWL_SPEC.md`; confirm the exact column names/types against the design before execution.
- Existing `database/03_documents.sql` and `database/04_document_chunks.sql` define the older `documents` / `document_chunks` schema. This draft uses `vbpl_*` table names to avoid silently colliding with those tables. Decide whether these should coexist or replace/migrate the legacy schema.
- Confirm whether the version table should store full `extracted_text` and `normalized_text`, or only paths and hashes. The draft includes both nullable text columns to support incomplete crawl/review states.
- If positions must map to physical PDF page coordinates rather than normalized-text character offsets, add page/coordinate columns before execution.
- Confirm the document-status ownership rule when a document has multiple versions. Each version snapshots `scope_status`; the registry also stores the current scope decision.
- Confirm RLS policies and which Supabase roles may read/write each table. RLS is enabled with no client policies, so `anon`/`authenticated` access is denied until policies are added; service-role access remains available.
- Confirm whether the chunk key should be deterministic instead of UUID and whether chunk hashing should use UTF-8 bytes of exact stored `content` (recommended).
- The SQL assumes `pgvector` is enabled before execution (`database/01_extensions.sql`). Embedding storage is nullable and no vector index is created in this phase.

The DDL is idempotent for initial table/index creation, but `CREATE TABLE IF NOT EXISTS` does not reconcile an already existing table with a different schema. Review and choose a migration plan before running it.
