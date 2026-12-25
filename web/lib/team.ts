/**
 * Warstudio YT team directory helpers.
 *
 * Team members are read from the public `team_members` Supabase table using the
 * same read-only anon-key + RLS model as the videos catalog. No writes happen
 * from the browser; the service-role key is never used here.
 */

export type TeamStatus = "active" | "away" | "offline";
export type TeamFilter = "all" | TeamStatus;

export interface TeamMember {
  id: string;
  name: string;
  role: string;
  email: string | null;
  avatar_url: string | null;
  status: TeamStatus;
  created_at: string;
}

export const TEAM_STATUS_OPTIONS: { value: TeamFilter; label: string }[] = [
  { value: "all", label: "All" },
  { value: "active", label: "Active" },
  { value: "away", label: "Away" },
  { value: "offline", label: "Offline" },
];

export const TEAM_STATUS_LABELS: Record<TeamStatus, string> = {
  active: "Active",
  away: "Away",
  offline: "Offline",
};

const STATUS_ORDER: Record<TeamStatus, number> = { active: 0, away: 1, offline: 2 };

/** Two-letter initials for an avatar fallback (e.g. "Rakib Hasan" -> "RH"). */
export function getInitials(name: string): string {
  const parts = name.trim().split(/\s+/u).filter(Boolean);
  if (parts.length === 0) return "?";
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
}

/** Active members first, then away, then offline; alphabetical within a status. */
export function sortTeamMembers(members: TeamMember[]): TeamMember[] {
  return [...members].sort(
    (a, b) => STATUS_ORDER[a.status] - STATUS_ORDER[b.status] || a.name.localeCompare(b.name),
  );
}

export function filterTeamMembers(
  members: TeamMember[],
  status: TeamFilter,
  query: string,
): TeamMember[] {
  const needle = query.trim().toLocaleLowerCase("bn");
  return members.filter((member) => {
    if (status !== "all" && member.status !== status) return false;
    if (!needle) return true;
    const haystack = [member.name, member.role, member.email ?? ""]
      .join(" ")
      .toLocaleLowerCase("bn");
    return haystack.includes(needle);
  });
}

/** Only allow http(s) avatar URLs; anything else returns null (initials fallback). */
export function safeAvatarUrl(value: string | null): string | null {
  if (!value) return null;
  try {
    const url = new URL(value);
    return url.protocol === "https:" || url.protocol === "http:" ? url.toString() : null;
  } catch {
    return null;
  }
}
