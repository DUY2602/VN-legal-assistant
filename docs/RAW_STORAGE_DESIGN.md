# Private Raw-Storage Design (`vbpl-raw-archive`)

## Purpose
Store each crawled legal document's **original raw file(s)** (`html`, `pdf`, `doc`, `docx` currently in `../VN-legal-raw-archive/`) and **normalized full text** (`normalized.txt` in `data/crawl_manifests/`) in a **private** Supabase Storage bucket so our backend can serve verbatim legal citations from our own verified archive rather than linking users out to `vbpl.vn`.

## Bucket & Access Model
- **Bucket ID**: `vbpl-raw-archive`
- **Visibility**: `public = FALSE` (private bucket; no public URLs)
- **Access**: Server-side reads and uploads use `SUPABASE_SERVICE_ROLE_KEY` (`service_role`) only. No `anon` or `authenticated` Storage policies are created, and `public.vbpl_raw_storage_objects` has RLS enabled with default-deny for `anon`/`authenticated`.
- **Citation target**: All user-facing citations resolve to our internal document viewer endpoint (backed by `vbpl_raw_storage_objects` + `vbpl_structure_nodes` + `vbpl_chunk_evidence`). `source_url` (`vbpl.vn`) is stored as provenance metadata only.

## Object Path Layout
```text
vbpl/{vbpl_id}/{crawled_at_compact}/{asset_kind_or_filename}
```
Examples for `vbpl_id = 16748`, `crawled_at = 20261210T135405+0700`:
- `vbpl/16748/20261210T135405+0700/raw/16748.html` (`asset_kind = 'raw_original'`)
- `vbpl/16748/20261210T135405+0700/normalized.txt` (`asset_kind = 'normalized_text'`)
- `vbpl/16748/20261210T135405+0700/extracted.txt` (`asset_kind = 'extracted_text'`)
- `vbpl/16748/20261210T135405+0700/manifest.json` (`asset_kind = 'manifest_json'`)

## Metadata Schema (`public.vbpl_raw_storage_objects`)
Defined in [09_vbpl_structure_tree.sql](file:///c:/Uni/COS40005%20Project%20A/Project%20Building/VN-legal-assistant/database/09_vbpl_structure_tree.sql):
- **Identity & FK**: `object_id`, `(version_id, vbpl_id)` -> `public.vbpl_document_versions(version_id, vbpl_id)`
- **Asset classification**: `asset_kind` (`raw_original`, `extracted_text`, `normalized_text`, `manifest_json`), `file_format`, `content_type`, `original_filename`
- **Integrity & provenance**: `sha256` (verified against `manifest.json` / disk before and after upload), `size_bytes`, `crawled_at`, `source_url`
- **Idempotency**: `UNIQUE (bucket_id, object_path)` and `UNIQUE (vbpl_id, version_id, asset_kind, sha256)`
- **Upload state**: `upload_status` (`pending_upload` -> `uploaded` -> `verified` | `failed`), `uploaded_at`

## Proposed Upload Step (Pending John's Approval — Do NOT Run Yet)
1. **Apply DDL**: John reviews and runs [09_vbpl_structure_tree.sql](file:///c:/Uni/COS40005%20Project%20A/Project%20Building/VN-legal-assistant/database/09_vbpl_structure_tree.sql) in the Supabase SQL Editor to create `vbpl_structure_nodes`, `vbpl_chunk_evidence`, `vbpl_raw_storage_objects`, and the private `vbpl-raw-archive` bucket.
2. **Pre-upload scope filter**: Only upload documents with `scope_status = 'in_scope'` and `review_status = 'verified'` (excluding the 24 backlog docs: 17 `ocr_unverified`, 5 `empty_source`, 2 `source_mismatch`).
3. **Dry-run manifest check**: Verify local SHA-256 of every raw file and `normalized.txt` against `manifest.json` and `vbpl_document_versions`.
4. **Idempotent upload**: For each asset, check `vbpl_raw_storage_objects` by `(vbpl_id, version_id, asset_kind, sha256)`. Skip if already `verified`; otherwise upload to `vbpl-raw-archive` via `service_role`, record `upload_status = 'uploaded'`, then verify size/hash and mark `verified`.
