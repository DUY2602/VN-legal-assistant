-- Review-first migration: version history for public.internal_policies edits.
-- DO NOT run automatically. Owner reviews and executes manually in Supabase SQL Editor.

CREATE TABLE IF NOT EXISTS public.internal_policy_edit_versions (
  version_id       uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  policy_code      text NOT NULL REFERENCES public.internal_policies(code) ON DELETE RESTRICT,
  version_number   integer NOT NULL,
  title            text NOT NULL,
  content_text     text NOT NULL DEFAULT '',
  content_sha256   text NOT NULL DEFAULT '',
  summary          text NOT NULL DEFAULT '',
  edited_by        text NOT NULL DEFAULT 'admin',
  created_at       timestamptz NOT NULL DEFAULT now(),
  UNIQUE (policy_code, version_number)
);

CREATE INDEX IF NOT EXISTS idx_policy_edit_versions_code_created
  ON public.internal_policy_edit_versions (policy_code, created_at DESC);

ALTER TABLE public.internal_policy_edit_versions ENABLE ROW LEVEL SECURITY;

-- No anon/authenticated direct policies: server-side service_role only.
