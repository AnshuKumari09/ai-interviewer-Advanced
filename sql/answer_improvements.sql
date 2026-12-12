-- Run once in the Supabase SQL Editor.
create table if not exists public.answer_improvements (
  user_id      uuid not null references auth.users (id) on delete cascade,
  interview_id uuid not null references public.interviews (id) on delete cascade,
  answer_index int  not null,
  data         jsonb not null,
  created_at   timestamptz not null default now(),
  primary key (user_id, interview_id, answer_index)
);

-- Only the backend (service key) touches this table.
alter table public.answer_improvements enable row level security;
grant all on table public.answer_improvements to service_role;
