"""Manual-upload bundle and upload report.

When an automatic upload cannot run — missing credentials, an API error, a
network failure — the episode must not be lost. This module writes everything a
human needs to upload it by hand (video, thumbnail, title, description,
hashtags) next to a machine-readable report saying exactly where each platform
upload went.

Nothing here talks to a network, so it is safe to call on every run whether or
not the uploads succeeded.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

# File names inside out/. The render workflow globs these exact prefixes to
# attach them to the CI artifact.
FILE_NAMES = {
    "title": "title_{stamp}.txt",
    "description": "description_{stamp}.txt",
    "hashtags": "hashtags_{stamp}.txt",
    "report": "report_{stamp}.json",
}


def build_report(
    *,
    episode: int,
    category: str,
    genre: str,
    stamp: str,
    video_file: str,
    title: str,
    thumbnail_file: str | None = None,
    generated_at: str,
    youtube_ok: bool,
    youtube_detail: str,
    facebook_ok: bool,
    facebook_detail: str,
    duration_sec: float | None = None,
    word_count: int | None = None,
) -> dict:
    """Assemble the machine-readable upload report."""
    manual_required = not (youtube_ok or facebook_ok)
    report = {
        "episode": episode,
        "category": category,
        "genre": genre,
        "stamp": stamp,
        "video_file": video_file,
        "thumbnail_file": thumbnail_file,
        "title": title,
        "generated_at": generated_at,
        "duration_sec": round(float(duration_sec), 1) if duration_sec else None,
        "word_count": word_count,
        "uploads": {
            "youtube": {"ok": youtube_ok, "detail": youtube_detail},
            "facebook": {"ok": facebook_ok, "detail": facebook_detail},
        },
        "manual_upload_required": manual_required,
    }
    if manual_required:
        report["next_step"] = (
            "out/ থেকে ভিডিও, থাম্বেল, টাইটেল, ডেসক্রিপশন ও হ্যাশট্যাগ ডাউনলোড করে "
            "ম্যানুয়ালি আপলোড করুন।"
        )
    return report


def write_bundle(
    out_dir: str | Path,
    stamp: str,
    *,
    title: str,
    description: str,
    hashtags: list[str],
    report: dict,
) -> dict[str, str]:
    """Write the title/description/hashtags/report files.

    Returns a mapping of role → path for the files that were written. A failure
    is swallowed per-file and reported as a missing key, because losing one text
    file must not abort the render.
    """
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    written: dict[str, str] = {}

    contents = {
        "title": title,
        "description": description,
        "hashtags": "\n".join(hashtags),
        "report": json.dumps(report, ensure_ascii=False, indent=2),
    }
    for role, template in FILE_NAMES.items():
        try:
            path = out / template.format(stamp=stamp)
            path.write_text(contents[role], encoding="utf-8")
            written[role] = str(path)
        except OSError:
            continue
    return written


# A Python traceback ends with something like "RuntimeError: the message".
_EXCEPTION_LINE = re.compile(
    r"^[A-Za-z_][\w.]*(?:Error|Exception|Warning|Interrupt)\b:?\s*(.*)$"
)


def short_reason(text: str, limit: int = 300) -> str:
    """Pull the part of a log that actually explains a failure.

    A failed subprocess usually ends with a traceback, and the useful part is
    the exception line plus whatever follows it — a multi-line exception message
    would otherwise be reduced to its last line, which is often just the closing
    pointer rather than the diagnosis.
    """
    lines = [line.strip() for line in (text or "").splitlines() if line.strip()]
    if not lines:
        return "কোনো বিস্তারিত পাওয়া যায়নি"

    # Use the *last* exception line: with "raise ... from exc" the traceback
    # carries two, and the final one is the one that actually stopped the run.
    start = None
    for i, line in enumerate(lines):
        if _EXCEPTION_LINE.match(line):
            start = i
    reason = " ".join(lines[start:]) if start is not None else lines[-1]

    if len(reason) > limit:
        reason = reason[:limit] + "…"
    return reason


def _format_duration(seconds) -> str:
    """Render a duration as m:ss so the log shows the real video length."""
    if not seconds:
        return "—"
    total = int(round(float(seconds)))
    return f"{total // 60}:{total % 60:02d}"


def format_summary(report: dict) -> str:
    """The human-readable 'where did it go / where not' block for the log."""
    yt = report.get("uploads", {}).get("youtube", {})
    fb = report.get("uploads", {}).get("facebook", {})
    lines = [
        "=" * 62,
        f"এপিসোড {report.get('episode')} ({report.get('category')}) — আপলোড রিপোর্ট",
        f"  ভিডিও      : {report.get('video_file')}",
        f"  দৈর্ঘ্য    : {_format_duration(report.get('duration_sec'))}",
        f"  থাম্বেল    : {report.get('thumbnail_file') or '— (তৈরি হয়নি)'}",
        f"  YouTube    : {'✅ হয়েছে' if yt.get('ok') else '❌ হয়নি'} — {yt.get('detail', '')}",
        f"  Facebook   : {'✅ হয়েছে' if fb.get('ok') else '❌ হয়নি'} — {fb.get('detail', '')}",
    ]
    if report.get("manual_upload_required"):
        lines.append("  ⚠️ ম্যানুয়াল আপলোড দরকার — out/ থেকে ফাইলগুলো নিন।")
    lines.append("=" * 62)
    return "\n".join(lines)
