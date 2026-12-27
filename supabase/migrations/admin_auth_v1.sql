-- =============================================================================
-- Migration: Admin Dashboard Login / RBAC v1 (Phương án A — review-first)
-- Path:      supabase/migrations/admin_auth_v1.sql
-- Status:    PLANNED — DO NOT auto-run. Owner executes manually in SQL Editor.
-- Scope:     Idempotent schema + Phương án A role UPDATE ONLY.
--            NO passwords, NO tokens, NO demo accounts, NO DROP/TRUNCATE/DELETE.
--            Does NOT touch vbpl_documents, vbpl_document_chunks, or SlackBot.
--
-- Pre-verified types (read-only):
--   public.admin_employees.id  -> bigint (bigserial PK from admin_dashboard_v2.sql)
--   public.set_updated_at()    -> re-declared idempotently via CREATE OR REPLACE
--
-- Security model:
--   RLS enabled on all 4 new tables with ZERO anon/public policies.
--   Only server-side `service_role` can read/write.
--   Single source of truth for login authority:
--     public.admin_employees.system_role IN ('user', 'admin')
--     AND public.admin_employees.is_active = true
--     AND public.admin_employees.is_authorised = true
--   `admin_user_accounts` intentionally has NO `role` column.
--   Legacy `admin_employees.role` (job title) and `access_level` are untouched
--   and do NOT grant login privileges.
-- =============================================================================

BEGIN;

-- Idempotent updated_at trigger helper: only create if missing (do not overwrite shared function)
DO $$
BEGIN
  IF to_regprocedure('public.set_updated_at()') IS NULL THEN
    EXECUTE $fn$
      CREATE FUNCTION public.set_updated_at()
      RETURNS trigger
      LANGUAGE plpgsql
      SECURITY INVOKER
      SET search_path = public
      AS $body$
      BEGIN
        NEW.updated_at := now();
        RETURN NEW;
      END;
      $body$;
    $fn$;
  END IF;
END;
$$;

-- -----------------------------------------------------------------------------
-- 1. Extend public.admin_employees (idempotent, legacy columns untouched)
-- -----------------------------------------------------------------------------
ALTER TABLE public.admin_employees
  ADD COLUMN IF NOT EXISTS system_role text NOT NULL DEFAULT 'user';

DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_constraint
    WHERE conname = 'chk_admin_employees_system_role'
      AND conrelid = 'public.admin_employees'::regclass
  ) THEN
    ALTER TABLE public.admin_employees
      ADD CONSTRAINT chk_admin_employees_system_role
      CHECK (system_role IN ('user', 'admin'));
  END IF;
END;
$$;

ALTER TABLE public.admin_employees
  ADD COLUMN IF NOT EXISTS is_authorised boolean NOT NULL DEFAULT false;

-- -----------------------------------------------------------------------------
-- 2. public.admin_user_accounts (NO role column — role lives in admin_employees)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.admin_user_accounts (
  id              bigserial PRIMARY KEY,
  employee_id     bigint NOT NULL UNIQUE
                    REFERENCES public.admin_employees(id) ON DELETE RESTRICT,
  email           text NOT NULL CHECK (email ~* '^[^@\s]+@[^@\s]+\.[^@\s]+$'),
  password_hash   text NOT NULL CHECK (btrim(password_hash) <> ''),
  is_active       boolean NOT NULL DEFAULT true,
  last_login_at   timestamptz,
  created_at      timestamptz NOT NULL DEFAULT now(),
  updated_at      timestamptz NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_admin_user_accounts_email_lower
  ON public.admin_user_accounts (lower(email));

DROP TRIGGER IF EXISTS trg_admin_user_accounts_updated_at ON public.admin_user_accounts;
CREATE TRIGGER trg_admin_user_accounts_updated_at
  BEFORE UPDATE ON public.admin_user_accounts
  FOR EACH ROW
  EXECUTE FUNCTION public.set_updated_at();

ALTER TABLE public.admin_user_accounts ENABLE ROW LEVEL SECURITY;

COMMENT ON TABLE public.admin_user_accounts IS
  'Login credentials linked 1:1 to admin_employees. No role column; authority always joined from admin_employees.system_role.';

-- -----------------------------------------------------------------------------
-- 3. public.admin_sessions (hash only — never store raw session tokens)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.admin_sessions (
  id               bigserial PRIMARY KEY,
  user_account_id  bigint NOT NULL
                     REFERENCES public.admin_user_accounts(id) ON DELETE RESTRICT,
  token_hash       text NOT NULL UNIQUE CHECK (token_hash ~ '^[0-9a-f]{64}$'),
  expires_at       timestamptz NOT NULL,
  revoked_at       timestamptz,
  created_at       timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_admin_sessions_user_active
  ON public.admin_sessions (user_account_id, expires_at DESC)
  WHERE revoked_at IS NULL;

ALTER TABLE public.admin_sessions ENABLE ROW LEVEL SECURITY;

COMMENT ON TABLE public.admin_sessions IS
  'Opaque server-side sessions (SHA-256 hex hash only). Every request JOINs admin_employees for live system_role/is_active/is_authorised.';

-- -----------------------------------------------------------------------------
-- 4. public.admin_password_resets (hash only — never store raw reset codes)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.admin_password_resets (
  id               bigserial PRIMARY KEY,
  user_account_id  bigint NOT NULL
                     REFERENCES public.admin_user_accounts(id) ON DELETE RESTRICT,
  code_hash        text NOT NULL CHECK (code_hash ~ '^[0-9a-f]{64}$'),
  expires_at       timestamptz NOT NULL,
  used_at          timestamptz,
  created_at       timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_admin_password_resets_user_open
  ON public.admin_password_resets (user_account_id, expires_at DESC)
  WHERE used_at IS NULL;

ALTER TABLE public.admin_password_resets ENABLE ROW LEVEL SECURITY;

COMMENT ON TABLE public.admin_password_resets IS
  'Single-use password reset codes stored as SHA-256 hex hashes only.';

-- -----------------------------------------------------------------------------
-- 5. public.admin_role_audit (who granted/revoked access for whom)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.admin_role_audit (
  id                  bigserial PRIMARY KEY,
  actor_employee_id   bigint NOT NULL
                        REFERENCES public.admin_employees(id) ON DELETE RESTRICT,
  target_employee_id  bigint NOT NULL
                        REFERENCES public.admin_employees(id) ON DELETE RESTRICT,
  old_system_role     text CHECK (old_system_role IS NULL OR old_system_role IN ('user', 'admin')),
  new_system_role     text NOT NULL CHECK (new_system_role IN ('user', 'admin')),
  old_is_authorised   boolean,
  new_is_authorised   boolean NOT NULL,
  created_at          timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_admin_role_audit_target_created
  ON public.admin_role_audit (target_employee_id, created_at DESC);

ALTER TABLE public.admin_role_audit ENABLE ROW LEVEL SECURITY;

COMMENT ON TABLE public.admin_role_audit IS
  'Immutable audit trail of system_role and is_authorised changes performed via HR tab.';

-- -----------------------------------------------------------------------------
-- 6. Phương án A — initial classification UPDATE (first-run bootstrap ONLY)
--    Runs ONLY when both admin_user_accounts and admin_role_audit are empty,
--    so re-running after launch will NEVER overwrite roles changed via HR tab.
--    admin + authorised : NV-001, NV-002
--    user  + authorised : NV-003, NV-004, NV-005, NV-006
--    blocked (false)    : NV-007, NV-008
-- -----------------------------------------------------------------------------
DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM public.admin_user_accounts LIMIT 1)
     AND NOT EXISTS (SELECT 1 FROM public.admin_role_audit LIMIT 1) THEN
    UPDATE public.admin_employees
    SET system_role = 'admin', is_authorised = true
    WHERE code IN ('NV-001', 'NV-002');

    UPDATE public.admin_employees
    SET system_role = 'user', is_authorised = true
    WHERE code IN ('NV-003', 'NV-004', 'NV-005', 'NV-006');

    UPDATE public.admin_employees
    SET system_role = 'user', is_authorised = false
    WHERE code IN ('NV-007', 'NV-008');
  END IF;
END;
$$;

COMMIT;

-- =============================================================================
-- Post-run read-only verification queries (run separately in SQL Editor):
--
--   -- 1) RLS enabled on all 4 new tables
--   SELECT tablename, rowsecurity
--   FROM pg_tables
--   WHERE schemaname = 'public'
--     AND tablename IN (
--       'admin_user_accounts',
--       'admin_sessions',
--       'admin_password_resets',
--       'admin_role_audit'
--     )
--   ORDER BY tablename;
--
--   -- 2) Phương án A classification for all 8 employees
--   SELECT code, department, access_level, is_active, is_authorised, system_role
--   FROM public.admin_employees
--   ORDER BY code;
--
--   -- 3) Row counts check (new tables = 0; employees = 8; policies = 50; edit_versions = 0)
--   SELECT 'admin_user_accounts' AS tbl, count(*) FROM public.admin_user_accounts
--   UNION ALL SELECT 'admin_sessions', count(*) FROM public.admin_sessions
--   UNION ALL SELECT 'admin_password_resets', count(*) FROM public.admin_password_resets
--   UNION ALL SELECT 'admin_role_audit', count(*) FROM public.admin_role_audit
--   UNION ALL SELECT 'admin_employees', count(*) FROM public.admin_employees
--   UNION ALL SELECT 'internal_policies', count(*) FROM public.internal_policies
--   UNION ALL SELECT 'vbpl_document_edit_versions', count(*) FROM public.vbpl_document_edit_versions;
-- =============================================================================
