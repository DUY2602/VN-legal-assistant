-- =========================================================================
-- 02_employees.sql
-- Quản trị danh sách nhân viên và ánh xạ tài khoản Slack
-- =========================================================================

CREATE TABLE IF NOT EXISTS public.employees (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    slack_user_id VARCHAR(64) UNIQUE,
    email VARCHAR(255) UNIQUE NOT NULL,
    full_name VARCHAR(255) NOT NULL,
    department VARCHAR(64) NOT NULL DEFAULT 'Engineering', -- 'Legal', 'Engineering', 'QA', 'HR', 'Product', 'General'
    role VARCHAR(64) NOT NULL DEFAULT 'Member',            -- 'Admin', 'Legal_Specialist', 'Lead', 'Member'
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Index tra cứu nhanh theo mã Slack và Email
CREATE INDEX IF NOT EXISTS idx_employees_slack_id ON public.employees(slack_user_id);
CREATE INDEX IF NOT EXISTS idx_employees_email ON public.employees(email);
