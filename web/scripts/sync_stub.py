"""Reference-only Supabase upsert helper for the existing video pipeline.

This module is intentionally not imported by run_daily.py. Set SUPABASE_URL and
SUPABASE_SERVICE_ROLE_KEY in the server/CI environment, then call upsert_video()
with one mapping. The service-role key is never read from source code or logged.
"""

from __future__ import annotations

import json
import os
import uuid
from typing import Any, Mapping
from urllib import error, request

ALLOWED_PLATFORMS = {"youtube", "facebook"}
ALLOWED_STATUSES = {"queued", "processing", "published", "failed"}
ALLOWED_CATEGORIES = {"horror", "kids_sheru"}
DEFAULT_CATEGORY = "horror"
PAYLOAD_FIELDS = {
    "id",
    "episode_number",
    "title",
    "platform",
    "status",
    "category",
    "external_id",
    "video_url",
    "duration_sec",
    "error_message",
    "created_at",
}


def _environment() -> tuple[str, str]:
    base_url = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
    service_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    if not base_url:
        raise RuntimeError("SUPABASE_URL is required for the sync helper.")
    if not service_key:
        raise RuntimeError("SUPABASE_SERVICE_ROLE_KEY is required for the sync helper.")
    if not base_url.startswith(("https://", "http://")):
        raise RuntimeError("SUPABASE_URL must be an http(s) URL.")
    return base_url, service_key


def _validate_payload(video: Mapping[str, Any]) -> dict[str, Any]:
    if not isinstance(video, Mapping):
        raise TypeError("video must be a mapping with one row of video data.")
    unknown = set(video) - PAYLOAD_FIELDS
    if unknown:
        raise ValueError(f"Unsupported video fields: {', '.join(sorted(unknown))}")

    payload = dict(video)
    payload.setdefault("id", str(uuid.uuid4()))
    payload.setdefault("status", "queued")
    try:
        payload["id"] = str(uuid.UUID(str(payload["id"])))
    except (ValueError, TypeError, AttributeError):
        raise ValueError("id must be a valid UUID when supplied.") from None

    episode_number = payload.get("episode_number")
    if isinstance(episode_number, bool) or not isinstance(episode_number, int) or episode_number <= 0:
        raise ValueError("episode_number must be a positive integer.")
    title = payload.get("title")
    if not isinstance(title, str) or not title.strip():
        raise ValueError("title must be a non-empty string.")
    platform = payload.get("platform")
    if platform not in ALLOWED_PLATFORMS:
        raise ValueError("platform must be 'youtube' or 'facebook'.")
    status = payload.get("status")
    if status not in ALLOWED_STATUSES:
        raise ValueError("status must be queued, processing, published, or failed.")
    category = payload.setdefault("category", DEFAULT_CATEGORY)
    if category not in ALLOWED_CATEGORIES:
        raise ValueError("category must be 'horror' or 'kids_sheru'.")
    duration = payload.get("duration_sec")
    if duration is not None and (isinstance(duration, bool) or not isinstance(duration, int) or duration < 0):
        raise ValueError("duration_sec must be a non-negative integer or null.")
    for field in ("external_id", "video_url", "error_message", "created_at"):
        if field in payload and payload[field] is not None and not isinstance(payload[field], str):
            raise ValueError(f"{field} must be a string or null.")
    return payload


def upsert_video(video: Mapping[str, Any], *, timeout: float = 15.0) -> dict[str, Any]:
    """Upsert one videos row and return the representation returned by PostgREST.

    Supplying the same id updates that row. Omitting id creates a UUID, so a new
    call without an id intentionally inserts a new row. This is a reference API;
    it does not modify the existing Python pipeline automatically.
    """
    payload = _validate_payload(video)
    base_url, service_key = _environment()
    endpoint = f"{base_url}/rest/v1/videos?on_conflict=id"
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = request.Request(
        endpoint,
        data=body,
        method="POST",
        headers={
            "apikey": service_key,
            "Authorization": f"Bearer {service_key}",
            "Content-Type": "application/json",
            "Prefer": "resolution=merge-duplicates,return=representation",
        },
    )
    try:
        with request.urlopen(req, timeout=timeout) as response:
            response_body = response.read().decode("utf-8")
            rows = json.loads(response_body)
    except error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:500]
        raise RuntimeError(f"Supabase upsert failed (HTTP {exc.code}): {detail}") from None
    except error.URLError as exc:
        raise RuntimeError(f"Supabase upsert could not connect: {exc.reason}") from None
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise RuntimeError("Supabase returned an invalid JSON response.") from None
    if not isinstance(rows, list) or not rows or not isinstance(rows[0], dict):
        raise RuntimeError("Supabase did not return the upserted row.")
    return rows[0]


def main() -> int:
    """Read one JSON object from stdin; secrets remain in environment variables."""
    try:
        video = json.load(__import__("sys").stdin)
        row = upsert_video(video)
        print(json.dumps({"id": row.get("id"), "status": row.get("status")}, ensure_ascii=False))
        return 0
    except (json.JSONDecodeError, TypeError, ValueError, RuntimeError) as exc:
        print(f"sync_stub: {exc}", file=__import__("sys").stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
