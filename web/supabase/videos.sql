-- Warstudio YT video catalog
-- Run this in the Supabase SQL Editor as a project owner/administrator.
-- Supabase projects already provide gen_random_uuid(); the extension is kept
-- for compatibility with standard PostgreSQL installations that support it.
create extension if not exists pgcrypto;

create table if not exists public.videos (
  id uuid primary key default gen_random_uuid(),
  episode_number integer not null check (episode_number > 0),
  title text not null check (length(btrim(title)) > 0),
  platform text not null check (platform in ('youtube', 'facebook')),
  status text not null default 'queued' check (
    status in ('queued', 'processing', 'published', 'failed')
  ),
  external_id text,
  video_url text,
  duration_sec integer check (duration_sec is null or duration_sec >= 0),
  error_message text,
  category text not null default 'horror',
  created_at timestamptz not null default now()
);

-- Content category: 'horror' for the original channel, 'kids_sheru' for the
-- family-safe Sheru Bhai kids shorts configured in prompts/kids_sheru_shorts.json.
-- Rows written before this column existed keep the original horror channel.
alter table public.videos
  add column if not exists category text not null default 'horror';

create index if not exists videos_episode_created_idx
  on public.videos (episode_number desc, created_at desc);

create index if not exists videos_category_created_idx
  on public.videos (category, created_at desc);

-- The dashboard uses the public anon key. RLS deliberately exposes only SELECT;
-- writes must use a server-side integration with the service-role key.
alter table public.videos enable row level security;

revoke all on table public.videos from anon, authenticated;
grant select on table public.videos to anon, authenticated;

drop policy if exists videos_public_read_only on public.videos;
create policy videos_public_read_only
  on public.videos
  for select
  to anon, authenticated
  using (true);

comment on policy videos_public_read_only on public.videos is
  'Public read-only catalog access. No public INSERT, UPDATE, or DELETE privilege.';
