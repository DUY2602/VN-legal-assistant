-- Migration 10: Live Knowledge Base tables for knowledgebase-monitoring
-- Safe & idempotent: does NOT alter or delete vbpl_documents, vbpl_document_versions, or vbpl_document_chunks.
-- RLS is enabled with NO anon/public policies; only server-side service_role can read/write.

create table if not exists public.vbpl_knowledge_clusters (
  cluster_id text primary key,
  level text not null check (level in ('overflow_parent', 'shelf', 'compartment')),
  parent_cluster_id text,
  topic_name text not null,
  primary_zone text not null,
  related_zones jsonb not null default '[]'::jsonb,
  member_count integer not null default 0,
  child_cluster_ids jsonb not null default '[]'::jsonb,
  key_entities jsonb not null default '[]'::jsonb,
  summary_preview text,
  summary_points jsonb not null default '[]'::jsonb,
  member_articles jsonb not null default '[]'::jsonb,
  content_sha256 text not null,
  snapshot_at timestamptz,
  updated_at timestamptz not null default now()
);

create index if not exists idx_vbpl_clusters_level on public.vbpl_knowledge_clusters (level);
create index if not exists idx_vbpl_clusters_zone on public.vbpl_knowledge_clusters (primary_zone);

create table if not exists public.vbpl_search_provisions (
  node_id text primary key,
  vbpl_id text not null,
  so_ky_hieu text,
  title text,
  zone text,
  label text,
  excerpt text,
  start_char integer,
  end_char integer,
  cluster_id text,
  topic_name text,
  content_sha256 text not null,
  updated_at timestamptz not null default now()
);

create index if not exists idx_vbpl_search_vbpl_id on public.vbpl_search_provisions (vbpl_id);
create index if not exists idx_vbpl_search_cluster on public.vbpl_search_provisions (cluster_id);

create table if not exists public.vbpl_graph_relations (
  relation_id text primary key,
  source_vbpl_id text not null,
  target_vbpl_id text,
  relation_type text not null,
  evidence_text text,
  evidence_start integer,
  evidence_end integer,
  content_sha256 text not null,
  updated_at timestamptz not null default now()
);

create index if not exists idx_vbpl_relations_src on public.vbpl_graph_relations (source_vbpl_id);

-- Strictly isolated waiting area (24 backlog documents); never mixed into vbpl_documents or search
create table if not exists public.vbpl_backlog_queue (
  vbpl_id text primary key,
  so_ky_hieu text,
  crawl_status text not null,
  review_status text not null,
  reason_group text,
  reason text,
  backlog_group text not null check (backlog_group in ('ocr', 'empty', 'quarantined')),
  updated_at timestamptz not null default now()
);

create table if not exists public.vbpl_document_fulltexts (
  vbpl_id text primary key,
  so_ky_hieu text,
  title text,
  domain_label text,
  normalized_sha256 text not null,
  normalized_text text not null,
  updated_at timestamptz not null default now()
);

alter table public.vbpl_knowledge_clusters enable row level security;
alter table public.vbpl_search_provisions enable row level security;
alter table public.vbpl_graph_relations enable row level security;
alter table public.vbpl_backlog_queue enable row level security;
alter table public.vbpl_document_fulltexts enable row level security;
