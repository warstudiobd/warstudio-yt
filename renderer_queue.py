import asyncio
import json
import sqlite3
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import edge_tts

DB_PATH = "warstudio_queue.db"
ASSETS_DIR = Path("assets")
OUT_DIR = Path("output")


def init_db() -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS jobs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_key TEXT UNIQUE NOT NULL,
                format_type TEXT NOT NULL,
                title_bn TEXT NOT NULL,
                description_bn TEXT NOT NULL,
                tags_json TEXT NOT NULL,
                script_bn TEXT NOT NULL,
                bg_media TEXT NOT NULL,
                voice_name TEXT NOT NULL,
                audio_path TEXT,
                video_path TEXT,
                publish_at_iso TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'queued',
                youtube_id TEXT,
                error_msg TEXT,
                updated_at TEXT NOT NULL
            )
            """
        )


def build_daily_mix_schedule(date_str: str, start_utc: datetime) -> list[tuple[str, str, str]]:
    formats = ["shorts"] * 7 + ["long"] * 3
    schedule = []
    for idx, fmt in enumerate(formats):
        pub_time = (start_utc + timedelta(hours=idx * 2)).strftime("%Y-%m-%dT%H:%M:%SZ")
        key = f"{date_str}:{idx+1}:{fmt}"
        schedule.append((key, fmt, pub_time))
    return schedule


async def synth_bengali_tts(text: str, out_mp3: Path, voice: str = "bn-BD-NabanitaNeural") -> None:
    communicate = edge_tts.Communicate(text=text, voice=voice)
    await communicate.save(str(out_mp3))


def render_video_ffmpeg(bg_media: Path, audio_mp3: Path, out_mp4: Path, format_type: str) -> None:
    if format_type == "shorts":
        vf = "scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,setsar=1"
    else:
        vf = "scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720,setsar=1"

    is_image = bg_media.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}
    cmd = ["ffmpeg", "-y"]
    if is_image:
        cmd += ["-loop", "1", "-i", str(bg_media)]
    else:
        cmd += ["-stream_loop", "-1", "-i", str(bg_media)]

    cmd += [
        "-i", str(audio_mp3),
        "-vf", vf,
        "-c:v", "libx264",
        "-preset", "ultrafast",
        "-crf", "26",
        "-c:a", "aac",
        "-b:a", "128k",
        "-shortest",
        str(out_mp4),
    ]
    subprocess.run(cmd, stdin=subprocess.DEVNULL, check=True)


def enqueue_plan(job_key: str, plan, bg_media: str, publish_at_iso: str, voice: str) -> None:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            INSERT OR IGNORE INTO jobs (
                job_key, format_type, title_bn, description_bn, tags_json,
                script_bn, bg_media, voice_name, publish_at_iso, status, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'queued', ?)
            """,
            (
                job_key,
                plan.format_type,
                plan.title_bn,
                plan.description_bn,
                json.dumps(plan.tags, ensure_ascii=False),
                plan.script_bn,
                bg_media,
                voice,
                publish_at_iso,
                datetime.now(timezone.utc).isoformat(),
            ),
        )


async def process_pending_jobs(upload_fn=None, token_path: str = "token.json", limit: int | None = None) -> None:
    init_db()
    query = (
        "SELECT id, format_type, title_bn, description_bn, tags_json, script_bn, bg_media, voice_name, publish_at_iso, video_path, status "
        "FROM jobs WHERE status IN ('queued', 'rendered', 'failed') ORDER BY id ASC"
    )
    params = ()
    if limit is not None:
        query += " LIMIT ?"
        params = (limit,)

    with sqlite3.connect(DB_PATH) as conn:
        rows = conn.execute(query, params).fetchall()

    for job_id, fmt, title, desc, tags_json, script, bg_media, voice, pub_iso, video_path, status in rows:
        try:
            mp3_path = OUT_DIR / f"job_{job_id}.mp3"
            mp4_path = Path(video_path) if video_path else (OUT_DIR / f"job_{job_id}_{fmt}.mp4")

            if status in ("queued", "failed"):
                await synth_bengali_tts(script, mp3_path, voice=voice)
                render_video_ffmpeg(Path(bg_media), mp3_path, mp4_path, fmt)
                status = "rendered"
                with sqlite3.connect(DB_PATH) as conn:
                    conn.execute(
                        "UPDATE jobs SET audio_path=?, video_path=?, status='rendered', error_msg=NULL, updated_at=? WHERE id=?",
                        (str(mp3_path), str(mp4_path), datetime.now(timezone.utc).isoformat(), job_id),
                    )

            if status == "rendered" and upload_fn:
                plan_obj = SimpleNamespace(
                    format_type=fmt,
                    title_bn=title,
                    description_bn=desc,
                    tags=json.loads(tags_json),
                    publish_at_iso=pub_iso,
                )
                yt_id = upload_fn(str(mp4_path), plan_obj, token_path=token_path)
                with sqlite3.connect(DB_PATH) as conn:
                    conn.execute(
                        "UPDATE jobs SET status='uploaded', youtube_id=?, updated_at=? WHERE id=?",
                        (yt_id, datetime.now(timezone.utc).isoformat(), job_id),
                    )
        except Exception as exc:
            with sqlite3.connect(DB_PATH) as conn:
                conn.execute(
                    "UPDATE jobs SET status='failed', error_msg=?, updated_at=? WHERE id=?",
                    (str(exc)[:500], datetime.now(timezone.utc).isoformat(), job_id),
                )
