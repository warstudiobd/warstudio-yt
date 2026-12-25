"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { SUPABASE_CLIENT_ERROR, supabase } from "@/lib/supabase";
import {
  TEAM_STATUS_LABELS,
  TEAM_STATUS_OPTIONS,
  filterTeamMembers,
  getInitials,
  safeAvatarUrl,
  sortTeamMembers,
  type TeamFilter,
  type TeamMember,
} from "@/lib/team";
import { AlertTriangleIcon, MailIcon, RefreshIcon, SearchIcon, SpinnerIcon, UsersIcon, XIcon } from "./icons";

function getErrorMessage(error: unknown, fallback: string): string {
  return error instanceof Error && error.message ? error.message : fallback;
}

export function TeamTab() {
  const [members, setMembers] = useState<TeamMember[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [statusFilter, setStatusFilter] = useState<TeamFilter>("all");
  const [search, setSearch] = useState("");

  const loadTeam = useCallback(async () => {
    setLoading(true);
    setError(null);
    if (!supabase) {
      setMembers([]);
      setLoading(false);
      setError(SUPABASE_CLIENT_ERROR);
      return;
    }
    try {
      const { data, error: queryError } = await supabase
        .from("team_members")
        .select("*")
        .order("created_at", { ascending: true })
        .limit(200);
      if (queryError) throw new Error(queryError.message);
      setMembers((data ?? []) as TeamMember[]);
    } catch (loadError) {
      setMembers([]);
      setError(getErrorMessage(loadError, "Supabase থেকে দলের তথ্য পড়া যায়নি।"));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadTeam();
  }, [loadTeam]);

  const sortedMembers = sortTeamMembers(members);
  const filteredMembers = filterTeamMembers(sortedMembers, statusFilter, search);
  const hasActiveFilters = statusFilter !== "all" || search.trim().length > 0;
  const activeCount = members.filter((member) => member.status === "active").length;
  const clearFilters = () => {
    setStatusFilter("all");
    setSearch("");
  };

  return (
    <section className="content-section team-section" id="team">
      <div className="section-heading">
        <div>
          <span className="section-kicker">05 / TEAM</span>
          <h2>আমাদের দল</h2>
          <p>পাইপলাইনে যুক্ত সদস্যদের তালিকা, ভূমিকা ও বর্তমান অবস্থা—সব এক জায়গায়।</p>
        </div>
        <button className="button button-ghost button-small refresh-button" type="button" onClick={() => void loadTeam()} disabled={loading}>
          {loading ? <SpinnerIcon className="spin" /> : <RefreshIcon />}Refresh
        </button>
      </div>

      <div className="team-summary">
        <span className="team-summary-item"><span className="team-summary-dot team-status-active" aria-hidden />{activeCount} active now</span>
        <span className="team-summary-item">{members.length} total members</span>
      </div>

      <div className="library-panel">
        <div className="library-toolbar">
          <div className="filter-tabs" role="group" aria-label="Filter team members by status">
            {TEAM_STATUS_OPTIONS.map((option) => (
              <button
                className={statusFilter === option.value ? "filter-tab filter-tab-active" : "filter-tab"}
                type="button"
                key={option.value}
                onClick={() => setStatusFilter(option.value)}
                aria-pressed={statusFilter === option.value}
              >
                {option.label}
                <span>{option.value === "all" ? members.length : members.filter((member) => member.status === option.value).length}</span>
              </button>
            ))}
          </div>
          <label className="search-box">
            <SearchIcon />
            <span className="sr-only">Search team members</span>
            <input
              type="search"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Search name, role or email…"
            />
            {search ? <button type="button" onClick={() => setSearch("")} aria-label="Clear search"><XIcon /></button> : null}
          </label>
        </div>
        <div className="library-meta">
          <span><UsersIcon />Showing {filteredMembers.length} of {members.length} members</span>
          {hasActiveFilters ? <button type="button" onClick={clearFilters}>Clear filters</button> : null}
        </div>
        {loading ? (
          <TeamLoading />
        ) : error ? (
          <TeamError message={error} onRetry={() => void loadTeam()} />
        ) : members.length === 0 ? (
          <TeamEmpty filtered={false} configured={Boolean(supabase)} onClear={clearFilters} />
        ) : filteredMembers.length === 0 ? (
          <TeamEmpty filtered configured={Boolean(supabase)} onClear={clearFilters} />
        ) : (
          <div className="team-grid">
            {filteredMembers.map((member) => (
              <TeamCard key={member.id} member={member} />
            ))}
          </div>
        )}
      </div>
    </section>
  );
}

function TeamCard({ member }: { member: TeamMember }) {
  const avatar = safeAvatarUrl(member.avatar_url);
  return (
    <article className="team-card">
      <div className="team-card-avatar" aria-hidden>
        {avatar ? <img src={avatar} alt="" loading="lazy" /> : <span className="team-card-initials">{getInitials(member.name)}</span>}
        <span className={`team-card-status-dot team-status-${member.status}`} title={TEAM_STATUS_LABELS[member.status]} />
      </div>
      <div className="team-card-body">
        <strong className="team-card-name">{member.name}</strong>
        <span className="team-card-role">{member.role}</span>
        <span className={`team-status-badge team-status-${member.status}`}>
          <span className="team-status-dot" aria-hidden />{TEAM_STATUS_LABELS[member.status]}
        </span>
        {member.email ? (
          <a className="team-card-email" href={`mailto:${member.email}`}><MailIcon />{member.email}</a>
        ) : null}
      </div>
    </article>
  );
}

function TeamLoading() {
  return (
    <div className="library-state" aria-live="polite" aria-busy="true">
      <SpinnerIcon className="spin state-icon" />
      <strong>দলের তালিকা লোড হচ্ছে…</strong>
      <p>Supabase থেকে সদস্যদের তথ্য আনা হচ্ছে।</p>
    </div>
  );
}

function TeamError({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <div className="library-state library-state-error" role="alert">
      <AlertTriangleIcon className="state-icon" />
      <strong>দলের তথ্য লোড করা যায়নি</strong>
      <p>{message}</p>
      <button className="button button-small" type="button" onClick={onRetry}><RefreshIcon />Try again</button>
    </div>
  );
}

function TeamEmpty({ filtered, configured, onClear }: { filtered: boolean; configured: boolean; onClear: () => void }) {
  if (filtered) {
    return (
      <div className="library-state">
        <SearchIcon className="state-icon" />
        <strong>কোনো সদস্য মেলেনি</strong>
        <p>সার্চ শব্দ বা status filter পরিবর্তন করে আবার চেষ্টা করুন।</p>
        <button className="button button-small button-ghost" type="button" onClick={onClear}>Clear filters</button>
      </div>
    );
  }
  return (
    <div className="library-state">
      <UsersIcon className="state-icon" />
      <strong>এখনো কোনো সদস্য নেই</strong>
      <p>{configured ? "Supabase team_members টেবিলে প্রথম সদস্য যোগ করলে দলের তালিকা এখানে দেখা যাবে।" : "ড্যাশবোর্ড চালু করতে web/.env.local-এ Supabase public env দুটি যোগ করুন।"}</p>
    </div>
  );
}
