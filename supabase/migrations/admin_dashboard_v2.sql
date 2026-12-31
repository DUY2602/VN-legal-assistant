-- =============================================================================
-- Migration: Admin Dashboard v2 (Supabase / Postgres)
-- Path:      supabase/migrations/admin_dashboard_v2.sql
-- Scope:     Schema ONLY — idempotent, NO secrets, NO destructive DDL/DML.
--            Does NOT touch vbpl_documents, vbpl_document_chunks, or live bot tables.
--
-- NOTE — Separated from warehouse crawl table:
--   `database/07_vbpl_warehouse_tables.sql` defines `public.vbpl_document_versions`
--   for crawl/extraction versions. Admin edit history uses a separate table
--   `public.vbpl_document_edit_versions` to avoid any naming or schema conflict.
--
-- Security model (matches database/10_vbpl_knowledgebase_live_tables.sql):
--   RLS is enabled on all 3 tables with NO anon/public policies.
--   Only server-side `service_role` (FastAPI admin backend) can read/write.
-- =============================================================================

-- Shared updated_at trigger helper (idempotent)
CREATE OR REPLACE FUNCTION public.set_updated_at()
RETURNS trigger
LANGUAGE plpgsql
SECURITY INVOKER
SET search_path = public
AS $$
BEGIN
  NEW.updated_at := now();
  RETURN NEW;
END;
$$;

-- -----------------------------------------------------------------------------
-- 1. vbpl_document_edit_versions — Admin edit version history for legal documents
--    (Kept separate from crawl table public.vbpl_document_versions.)
--    FK: vbpl_id (TEXT) -> public.vbpl_documents(vbpl_id) ON DELETE RESTRICT
--    (No ON DELETE CASCADE to prevent accidental loss of audit history.)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.vbpl_document_edit_versions (
  id              bigserial PRIMARY KEY,
  vbpl_id         text NOT NULL REFERENCES public.vbpl_documents(vbpl_id) ON DELETE RESTRICT,
  version_number  integer NOT NULL CHECK (version_number > 0),
  content_html    text NOT NULL DEFAULT '',
  content_text    text NOT NULL DEFAULT '',
  content_sha256  text CHECK (content_sha256 IS NULL OR content_sha256 ~ '^[0-9a-f]{64}$'),
  summary         text,
  edited_by       text NOT NULL DEFAULT 'admin',
  created_at      timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT uq_vbpl_doc_edit_versions_vbpl_num UNIQUE (vbpl_id, version_number)
);

CREATE INDEX IF NOT EXISTS idx_vbpl_doc_edit_versions_vbpl_created
  ON public.vbpl_document_edit_versions (vbpl_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_vbpl_doc_edit_versions_sha256
  ON public.vbpl_document_edit_versions (content_sha256)
  WHERE content_sha256 IS NOT NULL;

ALTER TABLE public.vbpl_document_edit_versions ENABLE ROW LEVEL SECURITY;

COMMENT ON TABLE public.vbpl_document_edit_versions IS
  'Immutable version history created when admins edit a legal document in Admin Dashboard.';

-- -----------------------------------------------------------------------------
-- 2. internal_policies — Replaces admin-dashboard/src/data/policiesData.json (50 rows)
--    Supports soft-delete / restore via scope_status ('in_scope' | 'removed').
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.internal_policies (
  id              bigserial PRIMARY KEY,
  code            text NOT NULL UNIQUE CHECK (btrim(code) <> ''),
  title           text NOT NULL CHECK (btrim(title) <> ''),
  category        text NOT NULL DEFAULT 'General People Policies',
  version         text NOT NULL DEFAULT '1.0',
  jurisdiction    text NOT NULL DEFAULT 'Toàn công ty',
  effective_date  date,
  status          text NOT NULL DEFAULT 'Draft'
                    CHECK (status IN ('Draft', 'In Review', 'Approved', 'Archived')),
  file_name       text,
  content_html    text NOT NULL DEFAULT '',
  content_text    text NOT NULL DEFAULT '',
  content_sha256  text CHECK (content_sha256 IS NULL OR content_sha256 ~ '^[0-9a-f]{64}$'),
  scope_status    text NOT NULL DEFAULT 'in_scope'
                    CHECK (scope_status IN ('in_scope', 'removed')),
  created_at      timestamptz NOT NULL DEFAULT now(),
  updated_at      timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_internal_policies_scope_category
  ON public.internal_policies (scope_status, category);

CREATE INDEX IF NOT EXISTS idx_internal_policies_status
  ON public.internal_policies (status);

CREATE INDEX IF NOT EXISTS idx_internal_policies_effective_date
  ON public.internal_policies (effective_date DESC NULLS LAST);

DROP TRIGGER IF EXISTS trg_internal_policies_updated_at ON public.internal_policies;
CREATE TRIGGER trg_internal_policies_updated_at
  BEFORE UPDATE ON public.internal_policies
  FOR EACH ROW
  EXECUTE FUNCTION public.set_updated_at();

ALTER TABLE public.internal_policies ENABLE ROW LEVEL SECURITY;

COMMENT ON TABLE public.internal_policies IS
  'Internal company policies migrated from policiesData.json + data/policies/*.md. Soft-delete uses scope_status=''removed''.';

-- -----------------------------------------------------------------------------
-- 3. admin_employees — Replaces INITIAL_EMPLOYEES in dashboardData.js (8 rows)
--    Strictly NO plaintext passwords or secrets stored here.
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.admin_employees (
  id              bigserial PRIMARY KEY,
  code            text NOT NULL UNIQUE CHECK (btrim(code) <> ''),
  full_name       text NOT NULL CHECK (btrim(full_name) <> ''),
  email           text NOT NULL UNIQUE CHECK (email ~* '^[^@\s]+@[^@\s]+\.[^@\s]+$'),
  role            text NOT NULL DEFAULT 'Viewer',
  access_level    text NOT NULL DEFAULT 'Viewer'
                    CHECK (access_level IN ('Admin', 'Editor', 'Viewer')),
  department      text NOT NULL DEFAULT '',
  is_active       boolean NOT NULL DEFAULT true,
  created_at      timestamptz NOT NULL DEFAULT now(),
  updated_at      timestamptz NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_admin_employees_email_lower
  ON public.admin_employees (lower(email));

CREATE INDEX IF NOT EXISTS idx_admin_employees_active_dept
  ON public.admin_employees (is_active, department);

DROP TRIGGER IF EXISTS trg_admin_employees_updated_at ON public.admin_employees;
CREATE TRIGGER trg_admin_employees_updated_at
  BEFORE UPDATE ON public.admin_employees
  FOR EACH ROW
  EXECUTE FUNCTION public.set_updated_at();

ALTER TABLE public.admin_employees ENABLE ROW LEVEL SECURITY;

COMMENT ON TABLE public.admin_employees IS
  'Admin Dashboard directory migrated from INITIAL_EMPLOYEES. No passwords are stored in this table.';

-- -----------------------------------------------------------------------------
-- Post-migration verification queries (run separately after executing above):
--
--   SELECT table_name, rowsecurity
--   FROM pg_tables
--   WHERE schemaname = 'public'
--     AND table_name IN ('vbpl_document_edit_versions', 'internal_policies', 'admin_employees')
--   ORDER BY table_name;
--
--   SELECT 'vbpl_document_edit_versions' AS tbl, count(*) FROM public.vbpl_document_edit_versions
--   UNION ALL
--   SELECT 'internal_policies', count(*) FROM public.internal_policies
--   UNION ALL
--   SELECT 'admin_employees', count(*) FROM public.admin_employees;
-- -----------------------------------------------------------------------------
