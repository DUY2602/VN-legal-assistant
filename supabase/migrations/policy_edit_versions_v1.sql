-- Review-first migration: version history for public.internal_policies edits.
-- DO NOT run automatically. Owner reviews and executes manually in Supabase SQL Editor.
-- Verified FK targets (from admin_dashboard_v2.sql):
--   public.internal_policies.code  -> text NOT NULL UNIQUE
--   public.admin_employees.code    -> text NOT NULL UNIQUE

BEGIN;

CREATE TABLE IF NOT EXISTS public.internal_policy_edit_versions (
  version_id       uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  policy_code      text NOT NULL REFERENCES public.internal_policies(code) ON DELETE RESTRICT,
  version_number   integer NOT NULL CHECK (version_number >= 1),
  title            text NOT NULL CHECK (btrim(title) <> ''),
  content_text     text NOT NULL DEFAULT '',
  content_sha256   text NOT NULL DEFAULT '',
  summary          text NOT NULL DEFAULT '',
  edited_by_code   text NOT NULL REFERENCES public.admin_employees(code) ON DELETE RESTRICT,
  created_at       timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT uq_policy_edit_versions_code_num UNIQUE (policy_code, version_number)
);

CREATE INDEX IF NOT EXISTS idx_policy_edit_versions_code_created
  ON public.internal_policy_edit_versions (policy_code, created_at DESC);

ALTER TABLE public.internal_policy_edit_versions ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON TABLE public.internal_policy_edit_versions FROM anon, authenticated;
GRANT ALL ON TABLE public.internal_policy_edit_versions TO service_role;

COMMENT ON TABLE public.internal_policy_edit_versions IS
  'Immutable edit version history for public.internal_policies. ON DELETE RESTRICT prevents history loss; edited_by_code references admin_employees(code).';

COMMIT;

-- Post-run verification (expected: row_count = 0, rowsecurity = true):
-- SELECT count(*) AS row_count FROM public.internal_policy_edit_versions;
-- SELECT schemaname, tablename, rowsecurity
--   FROM pg_tables
--  WHERE schemaname = 'public' AND tablename = 'internal_policy_edit_versions';
