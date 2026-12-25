"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { SUPABASE_CLIENT_ERROR, supabase } from "@/lib/supabase";
import {
  CATEGORY_OPTIONS,
  STATUS_OPTIONS,
  filterVideos,
  findDuplicateGroups,
  getLatestVideo,
  videoCategory,
  type CategoryFilter,
  type StatusFilter,
  type Video,
} from "@/lib/videos";
import type { WorkflowResponse } from "@/lib/workflow";
import { LatestEpisodeCard } from "./episode-card";
import { DuplicateWarning } from "./duplicate-warning";
import { EmptyState, EpisodeTable, ErrorState, LoadingState } from "./episode-table";
import { PromptStudio } from "./prompt-studio";
import { TeamTab } from "./team-tab";
import { WorkflowCard } from "./workflow-card";
import {
  AlertTriangleIcon,
  ArrowUpRightIcon,
  CheckIcon,
  ClockIcon,
  DatabaseIcon,
  FilmIcon,
  GithubIcon,
  PlayIcon,
  RefreshIcon,
  SearchIcon,
  ShieldIcon,
  SlidersIcon,
  SpinnerIcon,
  XIcon,
} from "./icons";

function getErrorMessage(error: unknown, fallback: string): string {
  return error instanceof Error && error.message ? error.message : fallback;
}

export function Dashboard() {
  const [videos, setVideos] = useState<Video[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [statusFilter, setStatusFilter] = useState<StatusFilter>("all");
  const [categoryFilter, setCategoryFilter] = useState<CategoryFilter>("all");
  const [search, setSearch] = useState("");
  const [workflow, setWorkflow] = useState<WorkflowResponse | null>(null);
  const [workflowLoading, setWorkflowLoading] = useState(true);
  const [workflowError, setWorkflowError] = useState<string | null>(null);

  const loadVideos = useCallback(async () => {
    setLoading(true);
    setError(null);
    if (!supabase) {
      setVideos([]);
      setLoading(false);
      setError(SUPABASE_CLIENT_ERROR);
      return;
    }
    try {
      const { data, error: queryError } = await supabase
        .from("videos")
        .select("*")
        .order("episode_number", { ascending: false })
        .order("created_at", { ascending: false })
        .limit(500);
      if (queryError) throw new Error(queryError.message);
      setVideos((data ?? []) as Video[]);
    } catch (loadError) {
      setVideos([]);
      setError(getErrorMessage(loadError, "Supabase থেকে ডেটা পড়া যায়নি।"));
    } finally {
      setLoading(false);
    }
  }, []);

  const loadWorkflow = useCallback(async () => {
    setWorkflowLoading(true);
    setWorkflowError(null);
    try {
      const response = await fetch("/api/workflow", { cache: "no-store" });
      const payload = (await response.json()) as WorkflowResponse;
      if (!response.ok) throw new Error(payload.error || "GitHub Actions status পাওয়া যায়নি।");
      setWorkflow(payload);
    } catch (loadError) {
      setWorkflow(null);
      setWorkflowError(getErrorMessage(loadError, "GitHub Actions status পাওয়া যায়নি।"));
    } finally {
      setWorkflowLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadVideos();
    void loadWorkflow();
  }, [loadVideos, loadWorkflow]);

  const refresh = useCallback(() => {
    void loadVideos();
    void loadWorkflow();
  }, [loadVideos, loadWorkflow]);

  const latestVideo = useMemo(() => getLatestVideo(videos), [videos]);
  const duplicateGroups = useMemo(() => findDuplicateGroups(videos), [videos]);
  const filteredVideos = useMemo(() => filterVideos(videos, statusFilter, search, categoryFilter), [videos, statusFilter, search, categoryFilter]);
  const hasActiveFilters = statusFilter !== "all" || categoryFilter !== "all" || search.trim().length > 0;
  const publishedCount = videos.filter((video) => video.status === "published").length;
  const activeCount = videos.filter((video) => video.status === "processing" || video.status === "queued").length;
  const failedCount = videos.filter((video) => video.status === "failed").length;
  const categoryCount = (value: CategoryFilter) =>
    value === "all" ? videos.length : videos.filter((video) => videoCategory(video) === value).length;
  const clearFilters = () => {
    setStatusFilter("all");
    setCategoryFilter("all");
    setSearch("");
  };

  return (
    <div className="site-shell" id="top">
      <header className="topbar">
        <a className="brand" href="#top" aria-label="Warstudio YT home">
          <span className="brand-mark"><PlayIcon /></span>
          <span className="brand-name">Warstudio <strong>YT</strong></span>
        </a>
        <nav className="main-nav" aria-label="Main navigation">
          <a href="#overview">Overview</a>
          <a href="#episodes">Episodes</a>
          <a href="#prompts">Prompts</a>
          <a href="#pipeline">Pipeline</a>
          <a href="#team">Team</a>
        </nav>
        <div className="header-status"><span className="header-status-dot" />Cloud pipeline</div>
      </header>

      <main>
        <section className="hero-section">
          <div className="hero-copy">
            <div className="hero-eyebrow"><span />WARSTUDIO / CLOUD STUDIO</div>
            <h1>আপনার গল্প,<br /><span>স্বয়ংক্রিয়ভাবে</span> প্রকাশ্য।</h1>
            <p className="hero-lede">পাইপলাইন, আপলোড অবস্থা ও সর্বশেষ এপিসোড—সব এক শক্তিশালী, নিরাপদ ড্যাশবোর্ডে।</p>
            <div className="hero-actions">
              <a className="button button-primary" href="#episodes">এপিসোড দেখুন <ArrowUpRightIcon /></a>
              <a className="button button-ghost" href="#pipeline">কীভাবে কাজ করে</a>
            </div>
            <div className="hero-proof"><span><DatabaseIcon />Supabase catalog</span><span><GithubIcon />Actions monitor</span><span><ShieldIcon />Read-only by default</span></div>
          </div>
          <div className="hero-visual" aria-hidden="true">
            <div className="visual-glow" />
            <div className="visual-frame">
              <div className="visual-topline"><span /><span /><span /></div>
              <div className="visual-content">
                <div className="visual-icon"><FilmIcon /></div>
                <div className="visual-line visual-line-wide" /><div className="visual-line visual-line-short" />
                <div className="visual-status"><span className="visual-status-dot" />PIPELINE ONLINE</div>
                <div className="visual-progress"><span /></div>
                <div className="visual-cards"><div>01 <span>Plan</span></div><div>02 <span>Render</span></div><div>03 <span>Publish</span></div></div>
              </div>
            </div>
            <div className="visual-caption"><ClockIcon />Daily render · 00:00 UTC</div>
          </div>
        </section>

        <section className="content-section" id="overview">
          <div className="section-heading">
            <div><span className="section-kicker">01 / OVERVIEW</span><h2>Studio at a glance</h2><p>আপনার ক্যাটালগের বর্তমান অবস্থা ও স্বয়ংক্রিয় পাইপলাইনের সাময়িক ছবি।</p></div>
            <button className="button button-ghost button-small refresh-button" type="button" onClick={refresh} disabled={loading || workflowLoading}>
              {loading || workflowLoading ? <SpinnerIcon className="spin" /> : <RefreshIcon />}Refresh
            </button>
          </div>
          <div className="overview-grid">
            <WorkflowCard data={workflow} loading={workflowLoading} error={workflowError} onRetry={() => void loadWorkflow()} />
            <div className="stats-grid">
              <div className="stat-card"><span className="stat-icon stat-icon-total"><FilmIcon /></span><span className="stat-label">Total episodes</span><strong>{loading ? "—" : videos.length}</strong><span className="stat-note">in the catalog</span></div>
              <div className="stat-card"><span className="stat-icon stat-icon-published"><CheckIcon /></span><span className="stat-label">Published</span><strong>{loading ? "—" : publishedCount}</strong><span className="stat-note">ready to watch</span></div>
              <div className="stat-card"><span className="stat-icon stat-icon-active"><SpinnerIcon /></span><span className="stat-label">In pipeline</span><strong>{loading ? "—" : activeCount}</strong><span className="stat-note">queued or rendering</span></div>
              <div className="stat-card"><span className="stat-icon stat-icon-failed"><AlertTriangleIcon /></span><span className="stat-label">Needs attention</span><strong>{loading ? "—" : failedCount}</strong><span className="stat-note">failed uploads</span></div>
            </div>
          </div>
        </section>

        <section className="content-section episodes-section" id="episodes">
          <div className="section-heading">
            <div><span className="section-kicker">02 / EPISODE LIBRARY</span><h2>সব এপিসোড, এক নজরে</h2><p>সর্বশেষ এপিসোড, আপলোড status এবং সম্ভাব্য ডুপ্লিকেট—একই জায়গায় দেখুন।</p></div>
          </div>
          <LatestEpisodeCard video={latestVideo} loading={loading} />
          <DuplicateWarning groups={duplicateGroups} />
          <div className="library-panel">
            <div className="library-toolbar">
              <div className="library-filters">
                <div className="filter-tabs" role="group" aria-label="Filter episodes by status">
                  {STATUS_OPTIONS.map((option) => (
                    <button className={statusFilter === option.value ? "filter-tab filter-tab-active" : "filter-tab"} type="button" key={option.value} onClick={() => setStatusFilter(option.value)} aria-pressed={statusFilter === option.value}>
                      {option.label}<span>{option.value === "all" ? videos.length : videos.filter((video) => video.status === option.value).length}</span>
                    </button>
                  ))}
                </div>
                <div className="filter-tabs filter-tabs-category" role="group" aria-label="Filter episodes by category">
                  {CATEGORY_OPTIONS.map((option) => (
                    <button className={categoryFilter === option.value ? "filter-tab filter-tab-active" : "filter-tab"} type="button" key={option.value} onClick={() => setCategoryFilter(option.value)} aria-pressed={categoryFilter === option.value}>
                      {option.label}<span>{categoryCount(option.value)}</span>
                    </button>
                  ))}
                </div>
              </div>
              <label className="search-box"><SearchIcon /><span className="sr-only">Search episodes</span><input type="search" value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search title, episode or ID…" />{search ? <button type="button" onClick={() => setSearch("")} aria-label="Clear search"><XIcon /></button> : null}</label>
            </div>
            <div className="library-meta"><span><SlidersIcon />Showing {filteredVideos.length} of {videos.length} episodes</span>{hasActiveFilters ? <button type="button" onClick={clearFilters}>Clear filters</button> : null}</div>
            {loading ? <LoadingState /> : error ? <ErrorState message={error} onRetry={() => void loadVideos()} /> : videos.length === 0 ? <EmptyState filtered={false} configured={Boolean(supabase)} onClear={clearFilters} /> : filteredVideos.length === 0 ? <EmptyState filtered configured={Boolean(supabase)} onClear={clearFilters} /> : <EpisodeTable videos={filteredVideos} />}
          </div>
        </section>

        <PromptStudio />

        <section className="content-section pipeline-section" id="pipeline">
          <div className="section-heading"><div><span className="section-kicker">04 / PIPELINE</span><h2>From idea to episode</h2><p>GitHub Actions-এর প্রতিদিনের run আপনার কন্টেন্ট তৈরি করে; ড্যাশবোর্ড শুধু ফলাফলগুলো পরিষ্কার করে দেখায়।</p></div></div>
          <div className="pipeline-grid">
            <article className="pipeline-step"><span className="step-number">01</span><span className="step-icon"><PlayIcon /></span><h3>Plan & create</h3><p>প্রতিদিনের এপিসোডের স্ক্রিপ্ট, ভিডিও ও মিউজিক পাইপলাইনে প্রস্তুত হয়।</p></article>
            <article className="pipeline-step"><span className="step-number">02</span><span className="step-icon"><SpinnerIcon /></span><h3>Render & upload</h3><p>YouTube ও Facebook-এ আপলোডের অগ্রগতি status হিসেবে Supabase-এ আসে।</p></article>
            <article className="pipeline-step"><span className="step-number">03</span><span className="step-icon"><CheckIcon /></span><h3>Publish & monitor</h3><p>সর্বশেষ run, দৈর্ঘ্য ও লিংক এই ড্যাশবোর্ড থেকে দ্রুত দেখা যায়।</p></article>
          </div>
          <div className="security-note"><ShieldIcon /><div><strong>নিরাপদভাবে সংযুক্ত</strong><p>ব্রাউজারে শুধু public anon key যায়; Supabase RLS শুধু read access দেয়। Service-role key কখনো ক্লায়েন্ট কোডে রাখবেন না।</p></div><a href="https://github.com/warstudiobd/warstudio-yt" target="_blank" rel="noreferrer noopener">View repository <ArrowUpRightIcon /></a></div>
        </section>

        <TeamTab />
      </main>

      <footer className="site-footer"><div className="brand"><span className="brand-mark"><PlayIcon /></span><span className="brand-name">Warstudio <strong>YT</strong></span></div><p>Built for a calmer, clearer publishing workflow.</p><span>Supabase + Next.js + GitHub Actions</span></footer>
    </div>
  );
}
