-- Warstudio YT team members (multi-user directory)
-- Mirrors the videos table security model: public read-only access via the
-- anon key, RLS enabled, no public writes. Run this in the Supabase SQL Editor
-- as a project owner/administrator.
create extension if not exists pgcrypto;

create table if not exists public.team_members (
  id uuid primary key default gen_random_uuid(),
  name text not null check (length(btrim(name)) > 0),
  role text not null check (length(btrim(role)) > 0),
  email text,
  avatar_url text,
  status text not null default 'active' check (status in ('active', 'away', 'offline')),
  created_at timestamptz not null default now()
);

create index if not exists team_members_name_idx
  on public.team_members (lower(name));

alter table public.team_members enable row level security;

revoke all on table public.team_members from anon, authenticated;
grant select on table public.team_members to anon, authenticated;

drop policy if exists team_members_public_read_only on public.team_members;
create policy team_members_public_read_only
  on public.team_members
  for select
  to anon, authenticated
  using (true);

comment on policy team_members_public_read_only on public.team_members is
  'Public read-only team directory. No public INSERT, UPDATE, or DELETE privilege.';
