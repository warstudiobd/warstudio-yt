"""Category-aware animated visual generation for the Warstudio pipeline.

Replaces the old ``assets/`` photo fallback — which produced a static or
near-black video — with procedurally animated backgrounds that always render
visible motion, plus an optional AI clip from the Agnes free API.

Everything in the procedural path runs on plain ffmpeg, so it works in CI with
no API keys and no GPU. The AI path is strictly optional: when
``AGNES_API_KEY`` is unset (or the request fails) the procedural background is
used instead, so a render never comes out black.
"""

from __future__ import annotations

import json
import os
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

WIDTH = 1280
HEIGHT = 720
FPS = 24

# ── Category visual styles ────────────────────────────────────────────────
# Palettes are chosen so the result is always *visible*: horror stays dark and
# moody but never pure black, kids is bright and playful.
CATEGORY_STYLES: dict[str, dict] = {
    "horror": {
        # deep purple fading to dark blue — moody but clearly visible, never black
        "base": "gradients=s={w}x{h}:c0=0x4A2670:c1=0x141A2E:nb_colors=2:speed=0.035:r={fps}:d={dur}",
        "blobs": [
            # colour, size, alpha, x-amp, y-amp, x-speed, y-speed
            ("0x9E1B2E", 560, 0.32, 300, 190, 0.55, 0.42),
            ("0x2A5599", 420, 0.24, 230, 260, 0.34, 0.61),
        ],
        "grain": "noise=alls=12:allf=t+u",
        "extra": "vignette=PI/4",
    },
    "kids_sheru": {
        # bright sky blue into warm sunshine yellow
        "base": "gradients=s={w}x{h}:c0=0x8FD3FF:c1=0xFFE066:nb_colors=2:speed=0.05:r={fps}:d={dur}",
        "blobs": [
            ("0xFF6B9D", 380, 0.32, 330, 210, 1.10, 0.90),
            ("0x6BCB77", 300, 0.30, 280, 260, 0.85, 1.25),
            ("0x4D96FF", 260, 0.28, 380, 150, 1.45, 0.70),
        ],
        "grain": "noise=alls=4:allf=t",
        "extra": "",
    },
}

DEFAULT_STYLE = CATEGORY_STYLES["horror"]


def style_for(category: str) -> dict:
    """Return the visual style for a category, falling back to horror."""
    return CATEGORY_STYLES.get((category or "").strip().lower(), DEFAULT_STYLE)


# Stock-footage search terms per category. Used only when a Pexels/Pixabay API
# key is configured; otherwise the procedural background is used.
STOCK_QUERIES = {
    "horror": "dark horror shadow fog night",
    "kids_sheru": "bright colorful cartoon kids playful animation",
}


def stock_query_for(category: str) -> str:
    """Return a category-appropriate stock-footage search query."""
    return STOCK_QUERIES.get((category or "").strip().lower(), STOCK_QUERIES["horror"])


# Visual prompts handed to the AI clip generator (Agnes) when a key is set.
AI_VISUAL_PROMPTS = {
    "horror": (
        "Dark atmospheric horror scene, deep purple and blue fog drifting slowly, "
        "faint red glow, cinematic, moody lighting, no text, no people."
    ),
    "kids_sheru": (
        "Bright cheerful 2D cartoon animation, sky blue and sunshine yellow, "
        "bouncing colourful shapes, playful and family friendly, no text."
    ),
}


def ai_prompt_for(category: str) -> str:
    """Return the AI visual prompt for a category."""
    return AI_VISUAL_PROMPTS.get((category or "").strip().lower(), AI_VISUAL_PROMPTS["horror"])


def _blob_filter(colour: str, size: int, alpha: float, ax: int, ay: int, sx: float, sy: float) -> str:
    """A soft moving rectangle — cheap, reliable, and clearly animated.

    ``drawbox`` evaluates ``x``/``y`` as ffmpeg expressions where the timestamp
    variable is lowercase ``t`` (uppercase ``T`` is undefined).
    """
    return (
        f"drawbox=x='(iw-{size})/2+{ax}*sin(t*{sx})':"
        f"y='(ih-{size})/2+{ay}*cos(t*{sy})':"
        f"w={size}:h={size}:color={colour}@{alpha}:t=fill"
    )


def build_filter_chain(style: dict) -> str:
    """Assemble the ffmpeg filter chain for a style."""
    parts = [_blob_filter(*blob) for blob in style["blobs"]]
    if style.get("grain"):
        parts.append(style["grain"])
    if style.get("extra"):
        parts.append(style["extra"])
    parts.append("format=yuv420p")
    return ",".join(parts)


def generate_background(
    category: str,
    duration_sec: float,
    out_path: str | Path,
    width: int = WIDTH,
    height: int = HEIGHT,
    fps: int = FPS,
) -> str:
    """Render an animated background clip and return its path.

    Raises ``subprocess.CalledProcessError`` if ffmpeg fails; callers should
    treat that as fatal for the render rather than silently shipping a black
    video.
    """
    style = style_for(category)
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    duration = max(1.0, float(duration_sec))

    base = style["base"].format(w=width, h=height, fps=fps, dur=f"{duration:.2f}")
    cmd = [
        "ffmpeg", "-y",
        "-f", "lavfi", "-i", base,
        "-vf", build_filter_chain(style),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
        "-pix_fmt", "yuv420p", "-r", str(fps),
        "-t", f"{duration:.2f}",
        str(out),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return str(out)


# ── Optional AI clip (Agnes free API) ─────────────────────────────────────
AGNES_BASE_URL = os.getenv("AGNES_BASE_URL", "https://apihub.agnes-ai.com/v1")
AGNES_VIDEO_MODEL = os.getenv("AGNES_VIDEO_MODEL", "agnes-video-2.5-flash")


def _agnes_post(path: str, payload: dict, api_key: str, timeout: float) -> dict:
    req = urllib.request.Request(
        f"{AGNES_BASE_URL.rstrip('/')}{path}",
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _agnes_get(path: str, api_key: str, timeout: float) -> dict:
    req = urllib.request.Request(
        f"{AGNES_BASE_URL.rstrip('/')}{path}",
        headers={"Authorization": f"Bearer {api_key}"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def generate_ai_clip(
    prompt: str,
    out_path: str | Path,
    api_key: str | None = None,
    model: str | None = None,
    poll_timeout: float = 900.0,
    poll_interval: float = 15.0,
) -> str | None:
    """Generate one AI video clip via the Agnes free API.

    Returns the downloaded clip path, or ``None`` when no key is configured or
    the request fails — callers fall back to :func:`generate_background`.
    """
    key = (api_key or os.getenv("AGNES_API_KEY") or "").strip()
    if not key or not (prompt or "").strip():
        return None

    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    try:
        submitted = _agnes_post(
            "/videos",
            {"model": model or AGNES_VIDEO_MODEL, "prompt": prompt},
            key,
            timeout=60,
        )
    except (urllib.error.URLError, urllib.error.HTTPError, ValueError) as exc:
        print(f"[WARN] Agnes submit failed: {exc}", flush=True)
        return None

    video_id = str(submitted.get("id") or submitted.get("video_id") or "")
    if not video_id:
        print("[WARN] Agnes submit returned no video id", flush=True)
        return None

    deadline = time.time() + poll_timeout
    while time.time() < deadline:
        time.sleep(poll_interval)
        try:
            state = _agnes_get(f"/videos/{video_id}", key, timeout=60)
        except (urllib.error.URLError, urllib.error.HTTPError, ValueError) as exc:
            print(f"[WARN] Agnes poll failed: {exc}", flush=True)
            continue
        status = str(state.get("status") or "").lower()
        if status in ("completed", "succeeded", "success"):
            url = (state.get("metadata") or {}).get("url") or state.get("url") or ""
            if not url:
                return None
            try:
                urllib.request.urlretrieve(url, out)
            except Exception as exc:  # noqa: BLE001
                print(f"[WARN] Agnes download failed: {exc}", flush=True)
                return None
            return str(out)
        if status in ("failed", "error", "cancelled"):
            print(f"[WARN] Agnes clip failed: {state.get('error') or status}", flush=True)
            return None

    print("[WARN] Agnes clip timed out", flush=True)
    return None


def build_background(
    category: str,
    duration_sec: float,
    out_path: str | Path,
    ai_prompt: str | None = None,
) -> str:
    """Return a background clip path, preferring an AI clip when available.

    ``ai_prompt`` is the storyboard/visual prompt for the AI generator. When it
    is missing, or no ``AGNES_API_KEY`` is configured, or generation fails, the
    procedural animated background is used — so this never returns a black
    video.
    """
    out = Path(out_path)
    if ai_prompt:
        clip = generate_ai_clip(ai_prompt, out.with_suffix(".ai.mp4"))
        if clip:
            return clip
    return generate_background(category, duration_sec, out)
