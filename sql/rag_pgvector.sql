-- Run once in the Supabase SQL Editor.
-- Vector dimension (768) must match RAG_EMBEDDING_DIM in app/config.py.

create extension if not exists vector;

create table if not exists public.rag_documents (
  id              uuid primary key default gen_random_uuid(),
  user_id         uuid not null references auth.users (id) on delete cascade,
  source_type     text not null check (source_type in ('resume', 'jd')),
  source_id       uuid,
  title           text not null,
  filename        text,
  content_hash    text not null,
  embedding_model text not null,
  embedding_dim   int  not null,
  chunk_count     int  not null default 0,
  metadata        jsonb not null default '{}'::jsonb,
  created_at      timestamptz not null default now(),
  updated_at      timestamptz not null default now()
);

-- Prevents duplicate index rows when re-indexing the same resume/JD row.
create unique index if not exists rag_documents_user_source_uidx
  on public.rag_documents (user_id, source_type, source_id)
  where source_id is not null;

create index if not exists rag_documents_user_type_created_idx
  on public.rag_documents (user_id, source_type, created_at desc);

create table if not exists public.rag_chunks (
  id          uuid primary key default gen_random_uuid(),
  document_id uuid not null references public.rag_documents (id) on delete cascade,
  user_id     uuid not null references auth.users (id) on delete cascade,
  source_type text not null check (source_type in ('resume', 'jd')),
  chunk_index int  not null,
  section     text not null default 'general',
  content     text not null,
  metadata    jsonb not null default '{}'::jsonb,
  embedding   vector(768) not null,
  created_at  timestamptz not null default now(),
  unique (document_id, chunk_index)
);

create index if not exists rag_chunks_user_doc_idx
  on public.rag_chunks (user_id, document_id);

-- HNSW works cleanly even when the table starts empty (no training rows needed).
create index if not exists rag_chunks_embedding_hnsw_idx
  on public.rag_chunks using hnsw (embedding vector_cosine_ops);

-- Only the backend (service key) touches these tables.
alter table public.rag_documents enable row level security;
alter table public.rag_chunks enable row level security;

grant all on table public.rag_documents to service_role;
grant all on table public.rag_chunks to service_role;

-- Vector similarity search RPC, strictly scoped to p_user_id.
create or replace function public.match_rag_chunks(
  p_user_id         uuid,
  p_query_embedding vector(768),
  p_match_count     int default 5,
  p_document_ids    uuid[] default null,
  p_source_type     text default null,
  p_min_similarity  float default 0.0
)
returns table (
  id          uuid,
  document_id uuid,
  source_type text,
  chunk_index int,
  section     text,
  content     text,
  metadata    jsonb,
  similarity  float
)
language sql
stable
security invoker
as $$
  select
    c.id,
    c.document_id,
    c.source_type,
    c.chunk_index,
    c.section,
    c.content,
    c.metadata,
    (1 - (c.embedding <=> p_query_embedding))::float as similarity
  from public.rag_chunks c
  where c.user_id = p_user_id
    and (p_document_ids is null or c.document_id = any(p_document_ids))
    and (p_source_type is null or c.source_type = p_source_type)
    and (1 - (c.embedding <=> p_query_embedding)) >= coalesce(p_min_similarity, 0.0)
  order by c.embedding <=> p_query_embedding asc
  limit greatest(1, least(coalesce(p_match_count, 5), 50));
$$;

-- Lock RPC execution to backend service_role only.
revoke all on function public.match_rag_chunks(uuid, vector(768), int, uuid[], text, float)
  from public, anon, authenticated;
grant execute on function public.match_rag_chunks(uuid, vector(768), int, uuid[], text, float)
  to service_role;
