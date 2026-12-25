import { formatDateTime, formatDuration, safeExternalUrl, type Video } from "@/lib/videos";
import { CalendarIcon, ClockIcon, ExternalLinkIcon, FilmIcon, PlayIcon, SpinnerIcon } from "./icons";
import { PlatformBadge, StatusBadge } from "./status-badge";

export function LatestEpisodeCard({ video, loading = false }: { video: Video | null; loading?: boolean }) {
  if (loading) {
    return (
      <article className="latest-card latest-card-loading" aria-busy="true">
        <div className="latest-art latest-art-loading"><SpinnerIcon className="spin" /></div>
        <div className="latest-copy latest-copy-loading"><span className="eyebrow">Latest episode</span><div className="skeleton skeleton-title" /><div className="skeleton skeleton-line" /><div className="skeleton skeleton-line skeleton-line-short" /></div>
      </article>
    );
  }
  if (!video) {
    return (
      <article className="latest-card latest-card-empty">
        <div className="latest-art latest-art-empty"><FilmIcon /></div>
        <div className="latest-copy">
          <span className="eyebrow">Latest episode</span>
          <h3>এখনো কোনো এপিসোড নেই</h3>
          <p>Supabase-এ প্রথম এন্ট্রি যোগ হলে সর্বশেষ এপিসোড এখানে দেখা যাবে।</p>
        </div>
      </article>
    );
  }

  const videoUrl = safeExternalUrl(video.video_url);
  return (
    <article className="latest-card">
      <div className="latest-art" aria-hidden>
        <div className="art-orbit art-orbit-one" />
        <div className="art-orbit art-orbit-two" />
        <span className="art-episode">EP {String(video.episode_number).padStart(2, "0")}</span>
        <span className="art-play"><PlayIcon /></span>
        <span className="art-label">WARSTUDIO ORIGINAL</span>
      </div>
      <div className="latest-copy">
        <div className="latest-topline">
          <span className="eyebrow">Latest episode</span>
          <StatusBadge status={video.status} />
        </div>
        <h3>{video.title}</h3>
        <div className="latest-meta">
          <PlatformBadge platform={video.platform} />
          <span className="meta-item"><ClockIcon />{formatDuration(video.duration_sec)}</span>
          <span className="meta-item"><CalendarIcon />{formatDateTime(video.created_at)}</span>
        </div>
        {video.error_message ? <p className="episode-error">{video.error_message}</p> : null}
        <div className="latest-footer">
          {videoUrl ? (
            <a className="text-link" href={videoUrl} target="_blank" rel="noreferrer noopener">
              Watch episode <ExternalLinkIcon />
            </a>
          ) : (
            <span className="muted-link">Video link will appear here</span>
          )}
          {video.external_id ? <span className="external-id">ID · {video.external_id}</span> : null}
        </div>
      </div>
    </article>
  );
}
