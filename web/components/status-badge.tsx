import { cn } from "@/lib/cn";
import { PLATFORM_LABELS, type Platform, type VideoStatus } from "@/lib/videos";
import { FacebookIcon, YoutubeIcon } from "./icons";

const STATUS_STYLES: Record<VideoStatus, { label: string; className: string; dot: string }> = {
  published: { label: "Published", className: "status-published", dot: "bg-emerald-400" },
  processing: { label: "Processing", className: "status-processing", dot: "bg-sky-400" },
  queued: { label: "Queued", className: "status-queued", dot: "bg-amber-400" },
  failed: { label: "Failed", className: "status-failed", dot: "bg-rose-400" },
};

export function StatusBadge({ status, className }: { status: VideoStatus; className?: string }) {
  const style = STATUS_STYLES[status];
  return (
    <span className={cn("status-badge", style.className, className)}>
      <span className={cn("status-dot", style.dot)} aria-hidden />
      {style.label}
    </span>
  );
}

export function PlatformBadge({ platform, className }: { platform: Platform; className?: string }) {
  const Icon = platform === "youtube" ? YoutubeIcon : FacebookIcon;
  return (
    <span className={cn("platform-badge", `platform-${platform}`, className)}>
      <Icon className="platform-icon" />
      {PLATFORM_LABELS[platform]}
    </span>
  );
}
