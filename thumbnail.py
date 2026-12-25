"""Bangla thumbnail generation for the Warstudio pipeline.

Every episode now ships with a thumbnail rendered from its own title, so a
human uploading by hand has the whole bundle in one place.

Bengali needs real text shaping: conjuncts (ক্ষ) and reordered matras (ে) only
come out correct through a shaping engine, and PIL's plain ``draw.text`` does
not shape at all. So the text is shaped with ``uharfbuzz`` and rasterised
glyph-by-glyph with ``freetype-py``.

If no Bengali font can be found or fetched, :func:`build_thumbnail` logs a
warning and returns ``None`` — a missing thumbnail must never fail a render.
"""

from __future__ import annotations

import os
import urllib.error
import urllib.request
from pathlib import Path

# ── Fonts ──────────────────────────────────────────────────────────────────
# Noto Sans Bengali is the canonical free Bengali family. It is fetched on
# demand so the repository stays free of binary blobs.
FONT_REPO = "notofonts/noto-fonts"
FONT_FILE = "hinted/ttf/NotoSansBengali/NotoSansBengali-Bold.ttf"
FONT_API_URL = f"https://api.github.com/repos/{FONT_REPO}/contents/{FONT_FILE}"
FONT_RAW_URL = f"https://raw.githubusercontent.com/{FONT_REPO}/main/{FONT_FILE}"

_FONT_CANDIDATES = [
    os.getenv("THUMBNAIL_FONT", ""),
    str(Path.home() / ".warstudio" / "fonts" / "NotoSansBengali-Bold.ttf"),
    "/usr/share/fonts/truetype/noto/NotoSansBengali-Bold.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansBengali-Bold.ttf",
    # Android / Termux
    "/system/fonts/NotoSansBengali-Bold.ttf",
    "/system/fonts/NotoSansBengali-Regular.ttf",
]


def _download_font(dest: Path) -> bool:
    """Fetch Noto Sans Bengali into ``dest``. Returns True on success."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".part")
    for url in (FONT_API_URL, FONT_RAW_URL):
        try:
            req = urllib.request.Request(url)
            if "api.github.com" in url:
                # The contents API returns the raw file when this header is set.
                req.add_header("Accept", "application/vnd.github.raw")
            req.add_header("User-Agent", "warstudio-thumbnail")
            with urllib.request.urlopen(req, timeout=60) as resp:
                data = resp.read()
            # A real TTF starts with 0x00010000 or 'true'/'ttcf'.
            if len(data) < 50_000 or data[:4] not in (b"\x00\x01\x00\x00", b"true", b"ttcf"):
                continue
            tmp.write_bytes(data)
            tmp.replace(dest)
            return True
        except (urllib.error.URLError, urllib.error.HTTPError, OSError, ValueError):
            continue
    tmp.unlink(missing_ok=True)
    return False


def find_font() -> str | None:
    """Return a usable Bengali font path, downloading one if necessary."""
    for candidate in _FONT_CANDIDATES:
        if candidate and Path(candidate).is_file():
            return candidate
    dest = Path.home() / ".warstudio" / "fonts" / "NotoSansBengali-Bold.ttf"
    return str(dest) if _download_font(dest) else None


# ── Text shaping ───────────────────────────────────────────────────────────
def _shape(text: str, font_path: str, size: int):
    """Shape ``text`` into (glyph_infos, glyph_positions) using HarfBuzz."""
    import uharfbuzz as hb

    data = Path(font_path).read_bytes()
    face = hb.Face(data)
    font = hb.Font(face)
    # HarfBuzz works in 26.6 fixed point; scale/upem maps font units to pixels.
    font.scale = (size * 64, size * 64)
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(font, buf, {"kern": True, "liga": True})
    return buf.glyph_infos, buf.glyph_positions


def measure(text: str, font_path: str, size: int) -> float:
    """Advance width of ``text`` in pixels."""
    infos, positions = _shape(text, font_path, size)
    return sum(p.x_advance for p in positions) / 64.0


def wrap(text: str, font_path: str, size: int, max_width: float) -> list[str]:
    """Greedy word wrap using real glyph advances."""
    words = [w for w in text.split() if w]
    if not words:
        return [""]
    lines, current = [], ""
    for word in words:
        trial = f"{current} {word}".strip()
        if current and measure(trial, font_path, size) > max_width:
            lines.append(current)
            current = word
        else:
            current = trial
    if current:
        lines.append(current)
    return lines


def _draw_line(image, text: str, font_path: str, size: int, x: int, baseline_y: int, colour):
    """Rasterise one shaped line onto ``image`` with FreeType."""
    import freetype
    from PIL import Image

    infos, positions = _shape(text, font_path, size)
    face = freetype.Face(font_path)
    face.set_pixel_sizes(0, size)

    pen = 0.0
    for info, pos in zip(infos, positions):
        face.load_glyph(info.codepoint, freetype.FT_LOAD_RENDER | freetype.FT_LOAD_NO_BITMAP)
        bitmap = face.glyph.bitmap
        if bitmap.width and bitmap.rows:
            mask = Image.frombytes("L", (bitmap.width, bitmap.rows), bytes(bitmap.buffer))
            # FreeType's y axis points up; image y points down.
            gx = int(round(pen + pos.x_offset / 64 + face.glyph.bitmap_left))
            gy = int(round(baseline_y + pos.y_offset / 64 - face.glyph.bitmap_top))
            image.paste(colour, (gx, gy), mask)
        pen += pos.x_advance / 64.0
    return pen


# ── Card styles ────────────────────────────────────────────────────────────
THUMB_STYLES: dict[str, dict] = {
    "horror": {
        "bg_top": (30, 18, 52),
        "bg_bottom": (9, 11, 22),
        "accent": (198, 40, 62),
        "text": (255, 255, 255),
        "chip_bg": (150, 28, 44),
        "chip_text": (255, 255, 255),
        "label": "হরর গল্প",
        "blobs": [(158, 27, 46), (42, 85, 153)],
    },
    "kids_sheru": {
        "bg_top": (143, 211, 255),
        "bg_bottom": (255, 224, 102),
        "accent": (255, 107, 157),
        "text": (28, 28, 58),
        "chip_bg": (255, 107, 157),
        "chip_text": (255, 255, 255),
        "label": "শেরু ভাই",
        "blobs": [(255, 107, 157), (107, 203, 119)],
    },
}
DEFAULT_STYLE = THUMB_STYLES["horror"]


def style_for(category: str) -> dict:
    return THUMB_STYLES.get((category or "").strip().lower(), DEFAULT_STYLE)


def build_thumbnail(
    title: str,
    category: str,
    out_path: str | Path,
    width: int = 1280,
    height: int = 720,
    episode: int | None = None,
    label: str | None = None,
) -> str | None:
    """Render the episode title onto a category-coloured card.

    Returns the written path, or ``None`` when no Bengali font is available.
    """
    from PIL import Image, ImageDraw, ImageFilter, ImageOps

    font_path = find_font()
    if not font_path:
        print("[WARN] thumbnail: no Bengali font found — skipping thumbnail", flush=True)
        return None

    style = style_for(category)
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    # Vertical gradient background.
    gradient = Image.linear_gradient("L").resize((width, height))
    card = ImageOps.colorize(gradient, black=style["bg_top"], white=style["bg_bottom"]).convert("RGBA")

    # Soft drifting blobs, echoing the in-video background palette.
    blobs = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    bd = ImageDraw.Draw(blobs)
    r = int(min(width, height) * 0.42)
    for i, colour in enumerate(style["blobs"]):
        cx = int(width * (0.22 + 0.56 * i))
        cy = int(height * (0.30 if i % 2 == 0 else 0.72))
        bd.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(*colour, 70))
    card = Image.alpha_composite(card, blobs.filter(ImageFilter.GaussianBlur(r * 0.35)))

    draw = ImageDraw.Draw(card)
    margin = int(width * 0.06)
    is_vertical = height > width

    # Top-left label chip.
    chip_text = label or style["label"]
    chip_size = int(height * (0.032 if is_vertical else 0.042))
    chip_w = measure(chip_text, font_path, chip_size) + chip_size * 1.6
    chip_h = chip_size * 1.9
    draw.rounded_rectangle(
        [margin, margin, margin + chip_w, margin + chip_h],
        radius=chip_h // 2, fill=(*style["chip_bg"], 235),
    )
    _draw_line(card, chip_text, font_path, chip_size,
               int(margin + chip_size * 0.8), int(margin + chip_size * 1.32), style["chip_text"])

    # Top-right episode badge.
    if episode is not None:
        ep_text = f"পর্ব {episode}"
        ep_size = chip_size
        ep_w = measure(ep_text, font_path, ep_size)
        _draw_line(card, ep_text, font_path, ep_size,
                   int(width - margin - ep_w), int(margin + chip_size * 1.32), style["text"])

    # Title: shrink until the wrapped block fits both the width and the height.
    title_text = (title or "").strip() or "War Studio"
    title_size = int(height * (0.095 if is_vertical else 0.125))
    max_text_width = width - margin * 2
    max_block_h = height * (0.40 if is_vertical else 0.38)
    min_size = max(16, int(height * 0.022))

    lines: list[str] = []
    while title_size > min_size:
        lines = wrap(title_text, font_path, title_size, max_text_width)
        block_h = int(title_size * 1.28) * len(lines)
        fits_width = all(measure(l, font_path, title_size) <= max_text_width for l in lines)
        if fits_width and block_h <= max_block_h:
            break
        title_size -= 4
    else:
        # Even the smallest size is too long — cap the lines and ellipsise.
        lines = wrap(title_text, font_path, title_size, max_text_width)
        max_lines = max(1, int(max_block_h / (title_size * 1.28)))
        if len(lines) > max_lines:
            lines = lines[:max_lines]
            lines[-1] = lines[-1].rstrip() + "…"

    line_height = int(title_size * 1.28)
    block_h = line_height * len(lines)
    # Sit the block in the lower two-thirds so the chip stays clear.
    block_top = int(height * (0.62 if is_vertical else 0.58)) - block_h // 2

    # Accent bar above the title block.
    bar_w = int(width * 0.16)
    draw.rounded_rectangle(
        [margin, block_top - int(title_size * 0.55), margin + bar_w, block_top - int(title_size * 0.30)],
        radius=int(title_size * 0.12), fill=(*style["accent"], 255),
    )

    for i, line in enumerate(lines):
        baseline = block_top + line_height * i + int(title_size * 0.95)
        _draw_line(card, line, font_path, title_size, margin, baseline, style["text"])

    card.convert("RGB").save(out, "JPEG", quality=90)
    return str(out)
