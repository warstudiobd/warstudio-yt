export type Platform = "youtube" | "facebook";
export type VideoStatus = "queued" | "processing" | "published" | "failed";
export type StatusFilter = "all" | VideoStatus;

/**
 * Content category. `horror` is the original Warstudio channel; `kids_sheru`
 * is the family-safe "Sheru Bhai" kids shorts channel configured in
 * `prompts/kids_sheru_shorts.json`.
 */
export type Category = "horror" | "kids_sheru";
export type CategoryFilter = "all" | Category;

/** Rows written before the category column existed belong to the horror channel. */
export const DEFAULT_CATEGORY: Category = "horror";

export interface Video {
  id: string;
  episode_number: number;
  title: string;
  platform: Platform;
  status: VideoStatus;
  /** Absent on rows created before the category column was added. */
  category?: Category | string | null;
  external_id: string | null;
  video_url: string | null;
  duration_sec: number | null;
  error_message: string | null;
  created_at: string;
}

export interface DuplicateGroup {
  kind: "episode" | "title";
  key: string;
  label: string;
  videos: Video[];
}

export const STATUS_OPTIONS: { value: StatusFilter; label: string }[] = [
  { value: "all", label: "All" },
  { value: "published", label: "Published" },
  { value: "processing", label: "Processing" },
  { value: "queued", label: "Queued" },
  { value: "failed", label: "Failed" },
];

export const CATEGORY_OPTIONS: { value: CategoryFilter; label: string }[] = [
  { value: "all", label: "All" },
  { value: "horror", label: "Horror" },
  { value: "kids_sheru", label: "Kids Sheru" },
];

export const CATEGORY_LABELS: Record<Category, string> = {
  horror: "Horror",
  kids_sheru: "Kids Sheru",
};

export const PLATFORM_LABELS: Record<Platform, string> = {
  youtube: "YouTube",
  facebook: "Facebook",
};

/**
 * Resolve a video's category. Anything that is not explicitly `kids_sheru`
 * (including legacy rows without the column) is treated as the horror channel.
 */
export function videoCategory(video: Pick<Video, "category">): Category {
  return video.category === "kids_sheru" ? "kids_sheru" : DEFAULT_CATEGORY;
}

export function normalizeTitle(title: string): string {
  return title.normalize("NFKC").trim().replace(/\s+/gu, " ").toLocaleLowerCase("bn");
}

export function formatDuration(seconds: number | null | undefined): string {
  if (seconds === null || seconds === undefined || !Number.isFinite(seconds) || seconds < 0) {
    return "—";
  }
  const total = Math.round(seconds);
  const hours = Math.floor(total / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  const remainingSeconds = total % 60;
  if (hours > 0) {
    return `${hours}:${String(minutes).padStart(2, "0")}:${String(remainingSeconds).padStart(2, "0")}`;
  }
  return `${minutes}:${String(remainingSeconds).padStart(2, "0")}`;
}

export function formatDateTime(value: string | null | undefined): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return new Intl.DateTimeFormat("en-GB", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    timeZone: "UTC",
    hour12: false,
  }).format(date).replace(",", "") + " UTC";
}

export function getLatestVideo(videos: Video[]): Video | null {
  return [...videos].sort((a, b) => {
    if (b.episode_number !== a.episode_number) return b.episode_number - a.episode_number;
    return new Date(b.created_at).getTime() - new Date(a.created_at).getTime();
  })[0] ?? null;
}

export function filterVideos(
  videos: Video[],
  status: StatusFilter,
  query: string,
  category: CategoryFilter = "all",
): Video[] {
  const needle = query.trim().toLocaleLowerCase("bn");
  return videos.filter((video) => {
    if (status !== "all" && video.status !== status) return false;
    if (category !== "all" && videoCategory(video) !== category) return false;
    if (!needle) return true;
    const haystack = [
      video.title,
      String(video.episode_number),
      video.platform,
      video.status,
      CATEGORY_LABELS[videoCategory(video)],
      video.external_id ?? "",
    ].join(" ").toLocaleLowerCase("bn");
    return haystack.includes(needle);
  });
}

export function findDuplicateGroups(videos: Video[]): DuplicateGroup[] {
  const byEpisode = new Map<number, Video[]>();
  const byTitle = new Map<string, Video[]>();
  for (const video of videos) {
    const episodeRows = byEpisode.get(video.episode_number) ?? [];
    episodeRows.push(video);
    byEpisode.set(video.episode_number, episodeRows);
    const normalized = normalizeTitle(video.title);
    const titleRows = byTitle.get(normalized) ?? [];
    titleRows.push(video);
    byTitle.set(normalized, titleRows);
  }
  const groups: DuplicateGroup[] = [];
  for (const [episode_number, rows] of byEpisode) {
    if (rows.length > 1) {
      groups.push({ kind: "episode", key: String(episode_number), label: `Episode ${episode_number}`, videos: rows });
    }
  }
  for (const [key, rows] of byTitle) {
    if (rows.length > 1) {
      groups.push({ kind: "title", key, label: rows[0].title, videos: rows });
    }
  }
  return groups.sort((a, b) => b.videos.length - a.videos.length || a.label.localeCompare(b.label));
}

export function safeExternalUrl(value: string | null): string | null {
  if (!value) return null;
  try {
    const url = new URL(value);
    return url.protocol === "https:" || url.protocol === "http:" ? url.toString() : null;
  } catch {
    return null;
  }
}
