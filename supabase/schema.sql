-- MindRoute | Mental Wellness Crisis Response SOP Pipeline
-- Run this SQL in your Supabase project's SQL Editor.

create extension if not exists pgcrypto;

-- 1. User profiles linked to Supabase Auth users
create table if not exists public.profiles (
  id uuid primary key references auth.users(id) on delete cascade,
  email text,
  full_name text,
  created_at timestamptz not null default now()
);

-- 2. Escalated crisis review cases (no raw message stored by default)
create table if not exists public.cases (
  id uuid primary key default gen_random_uuid(),
  user_id uuid references auth.users(id) on delete set null,
  created_at timestamptz not null default now(),
  status text not null default 'needs_human_review'
    check (status in (
      'needs_human_review',
      'acknowledged',
      'in_progress',
      'resolved',
      'unable_to_contact',
      'referred_to_external_support'
    )),
  support_category text not null,
  escalation_required boolean not null default true,
  rule_version text not null,
  rule_reference text,
  sop_version text not null default '1.0',
  message_redacted text,
  assigned_responder_id uuid,
  acknowledged_at timestamptz,
  resolved_at timestamptz,
  responder_reply text,
  responded_at timestamptz,
  synthetic boolean not null default true
);

alter table public.cases add column if not exists responder_reply text;
alter table public.cases add column if not exists responded_at timestamptz;

-- 3. Append-only audit trail for case events
create table if not exists public.case_events (
  id uuid primary key default gen_random_uuid(),
  case_id uuid not null references public.cases(id) on delete cascade,
  actor_id uuid,
  actor_label text,
  event_type text not null,
  old_value text,
  new_value text,
  created_at timestamptz not null default now(),
  synthetic boolean not null default true
);

-- 4. User mental health / emotional support check-in history
create table if not exists public.wellness_checks (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  created_at timestamptz not null default now(),
  support_category text not null,
  human_review_required boolean not null default false,
  rule_reference text,
  sop_document_ids text[] not null default '{}',
  assistant_response text not null,
  case_id uuid references public.cases(id) on delete set null
);

-- 5. Authorized responders linked to Supabase Auth users
create table if not exists public.responders (
  id uuid primary key default gen_random_uuid(),
  auth_user_id uuid unique not null references auth.users(id) on delete cascade,
  display_name text not null,
  role text not null default 'responder' check (role in ('responder', 'admin')),
  active boolean not null default true,
  created_at timestamptz not null default now()
);

-- 6. Approved SOP registry
create table if not exists public.sop_documents (
  id text primary key,
  title text not null,
  version text not null,
  approval_status text not null check (approval_status in ('draft', 'review', 'approved', 'retired')),
  source_reference text,
  effective_date date,
  reviewed_at timestamptz
);

insert into public.sop_documents (id, title, version, approval_status, source_reference)
values
  ('SOP-001', 'Emotional Support SOP', '1.0', 'draft', 'knowledge_base/approved_project_sops/01_emotional_support_sop.md'),
  ('SOP-002', 'Crisis Escalation SOP', '1.0', 'draft', 'knowledge_base/approved_project_sops/02_crisis_escalation_sop.md'),
  ('SOP-003', 'Anxiety and Panic Distress SOP', '1.0', 'draft', 'knowledge_base/approved_project_sops/03_anxiety_and_panic_sop.md'),
  ('SOP-004', 'Referral and Resource SOP', '1.0', 'draft', 'knowledge_base/approved_project_sops/04_referral_and_resource_sop.md'),
  ('SOP-005', 'Depressive Mood and Low Motivation SOP', '1.0', 'draft', 'knowledge_base/approved_project_sops/05_depressive_mood_sop.md'),
  ('SOP-006', 'Academic, Work Stress, and Burnout SOP', '1.0', 'draft', 'knowledge_base/approved_project_sops/06_stress_and_burnout_sop.md'),
  ('SOP-007', 'Sleep Disruption and Insomnia Support SOP', '1.0', 'draft', 'knowledge_base/approved_project_sops/07_sleep_and_insomnia_sop.md'),
  ('SOP-008', 'Loneliness, Social Isolation, and Grief SOP', '1.0', 'draft', 'knowledge_base/approved_project_sops/08_loneliness_and_grief_sop.md'),
  ('SOP-009', 'Substance Use Concerns and Coping Support SOP', '1.0', 'draft', 'knowledge_base/approved_project_sops/09_substance_use_support_sop.md')
on conflict (id) do nothing;

-- Indexes for common queries
create index if not exists idx_wellness_checks_user_created on public.wellness_checks (user_id, created_at desc);
create index if not exists idx_cases_created on public.cases (created_at desc);
create index if not exists idx_case_events_case_created on public.case_events (case_id, created_at asc);

-- Automatically create a profile row when a Supabase Auth user signs up
create or replace function public.handle_new_user()
returns trigger
language plpgsql
security definer
set search_path = public
as $$
begin
  insert into public.profiles (id, email, full_name)
  values (
    new.id,
    new.email,
    coalesce(new.raw_user_meta_data ->> 'full_name', '')
  )
  on conflict (id) do update
    set email = excluded.email,
        full_name = coalesce(nullif(excluded.full_name, ''), public.profiles.full_name);
  return new;
end;
$$;

drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created
  after insert on auth.users
  for each row execute procedure public.handle_new_user();

-- Row Level Security (RLS)
alter table public.profiles enable row level security;
alter table public.cases enable row level security;
alter table public.case_events enable row level security;
alter table public.wellness_checks enable row level security;
alter table public.responders enable row level security;
alter table public.sop_documents enable row level security;

-- Helper check for active responders
create or replace function public.is_active_responder()
returns boolean
language sql
stable
security definer
set search_path = public
as $$
  select exists (
    select 1 from public.responders
    where auth_user_id = auth.uid()
      and active = true
  );
$$;

-- Profiles policies
drop policy if exists "Users can view own profile" on public.profiles;
create policy "Users can view own profile"
  on public.profiles for select
  using (auth.uid() = id);

drop policy if exists "Users can update own profile" on public.profiles;
create policy "Users can update own profile"
  on public.profiles for update
  using (auth.uid() = id);

-- Wellness checks policies
drop policy if exists "Users can view own wellness checks" on public.wellness_checks;
create policy "Users can view own wellness checks"
  on public.wellness_checks for select
  using (auth.uid() = user_id);

drop policy if exists "Users can create own wellness checks" on public.wellness_checks;
create policy "Users can create own wellness checks"
  on public.wellness_checks for insert
  with check (auth.uid() = user_id);

-- Cases policies
drop policy if exists "Users can view own cases" on public.cases;
create policy "Users can view own cases"
  on public.cases for select
  using (auth.uid() = user_id or public.is_active_responder());

drop policy if exists "Users can create own cases" on public.cases;
create policy "Users can create own cases"
  on public.cases for insert
  with check (auth.uid() = user_id);

drop policy if exists "Active responders can update cases" on public.cases;
create policy "Active responders can update cases"
  on public.cases for update
  using (public.is_active_responder());

-- Case events policies (append-only for responders / owner creation)
drop policy if exists "Active responders can view case events" on public.case_events;
create policy "Active responders can view case events"
  on public.case_events for select
  using (public.is_active_responder());

drop policy if exists "Authenticated users can insert case events" on public.case_events;
create policy "Authenticated users can insert case events"
  on public.case_events for insert
  with check (
    public.is_active_responder()
    or exists (
      select 1 from public.cases c
      where c.id = case_id and c.user_id = auth.uid()
    )
  );

-- Responders policies
drop policy if exists "Responders can view own record" on public.responders;
create policy "Responders can view own record"
  on public.responders for select
  using (auth.uid() = auth_user_id);

-- SOP documents policies
drop policy if exists "Authenticated users can read SOP documents" on public.sop_documents;
create policy "Authenticated users can read SOP documents"
  on public.sop_documents for select
  to authenticated
  using (true);
