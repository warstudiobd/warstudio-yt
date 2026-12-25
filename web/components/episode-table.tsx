import { formatDateTime, formatDuration, safeExternalUrl, type Video } from "@/lib/videos";
import { AlertTriangleIcon, ExternalLinkIcon, FilmIcon, RefreshIcon, SearchIcon, SpinnerIcon } from "./icons";
import { PlatformBadge, StatusBadge } from "./status-badge";

export function EpisodeTable({ videos }: { videos: Video[] }) {
  return (
    <div className="episode-table-wrap">
      <table className="episode-table">
        <caption>Episode catalog</caption>
        <thead><tr><th scope="col">Episode</th><th scope="col">Title</th><th scope="col">Platform</th><th scope="col">Status</th><th scope="col">Duration</th><th scope="col">Created (UTC)</th><th scope="col"><span className="sr-only">Link</span></th></tr></thead>
        <tbody>
          {videos.map((video) => {
            const url = safeExternalUrl(video.video_url);
            return (
              <tr key={video.id}>
                <td data-label="Episode"><span className="episode-number">EP {String(video.episode_number).padStart(2, "0")}</span></td>
                <td data-label="Title"><div className="table-title"><strong>{video.title}</strong>{video.external_id ? <span>{video.external_id}</span> : null}{video.error_message ? <small>{video.error_message}</small> : null}</div></td>
                <td data-label="Platform"><PlatformBadge platform={video.platform} /></td>
                <td data-label="Status"><StatusBadge status={video.status} /></td>
                <td data-label="Duration"><span className="table-muted">{formatDuration(video.duration_sec)}</span></td>
                <td data-label="Created"><span className="table-muted">{formatDateTime(video.created_at)}</span></td>
                <td data-label="Link">{url ? <a className="table-link" href={url} target="_blank" rel="noreferrer noopener" aria-label={`Open ${video.title}`}><ExternalLinkIcon /></a> : <span className="table-muted">—</span>}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

export function LoadingState() {
  return <div className="library-state" aria-live="polite" aria-busy="true"><SpinnerIcon className="spin state-icon" /><strong>Loading the episode catalog…</strong><p>Fetching the latest rows from Supabase.</p></div>;
}

export function ErrorState({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <div className="library-state library-state-error" role="alert">
      <AlertTriangleIcon className="state-icon" />
      <strong>ডেটা লোড করা যায়নি</strong>
      <p>{message}</p>
      <button className="button button-small" type="button" onClick={onRetry}><RefreshIcon />Try again</button>
    </div>
  );
}

export function EmptyState({ filtered, configured, onClear }: { filtered: boolean; configured: boolean; onClear: () => void }) {
  if (filtered) {
    return <div className="library-state"><SearchIcon className="state-icon" /><strong>কোনো এপিসোড মেলেনি</strong><p>সার্চ শব্দ বা status filter পরিবর্তন করে আবার চেষ্টা করুন।</p><button className="button button-small button-ghost" type="button" onClick={onClear}>Clear filters</button></div>;
  }
  return (
    <div className="library-state"><FilmIcon className="state-icon" /><strong>এখনো কোনো এন্ট্রি নেই</strong><p>{configured ? "Supabase videos টেবিলে প্রথম row যোগ করলে এপিসোড ক্যাটালগ এখানে দেখা যাবে।" : "ড্যাশবোর্ড চালু করতে web/.env.local-এ Supabase public env দুটি যোগ করুন।"}</p></div>
  );
}
