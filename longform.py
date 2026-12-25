"""Chapter-based generation for long-form video scripts.

A 10-20 minute Bangla narration is roughly 1500-3000 words. That is more than a
single LLM call returns reliably — the model truncates and the story stops
mid-sentence. So long-form categories are generated in two stages:

1. an **outline** call that fixes the title, description, tags and a list of
   chapter summaries;
2. one **chapter** call per summary, each writing a bounded amount of
   narration and receiving the tail of the previous chapter so the prose stays
   continuous.

The chapters are then stitched back into one script. Short-form categories keep
using the single-call path in ``run_daily.py``.
"""

from __future__ import annotations

import json
import re

DEFAULT_CHAPTERS = 8
DEFAULT_WORDS_PER_CHAPTER = 260
TAIL_CHARS = 320


def _clean_json(text: str) -> str:
    """Strip markdown fences that models like to wrap JSON in."""
    text = (text or "").strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text[:4].lower() == "json":
            text = text[4:]
    return text.strip()


def _guardrail_lines(config: dict) -> list[str]:
    """Hard content rules, shared by the outline and chapter prompts."""
    guardrails = config.get("guardrails")
    if not isinstance(guardrails, list) or not guardrails:
        return []
    return ["কঠোর নিয়ম (এগুলো ভঙ্গ করা যাবে না):"] + [f"  - {r}" for r in guardrails]


def chapter_count(config: dict) -> int:
    """How many chapters to split a long-form story into."""
    fmt = config.get("format") or {}
    try:
        n = int(fmt.get("chapters") or DEFAULT_CHAPTERS)
    except (TypeError, ValueError):
        n = DEFAULT_CHAPTERS
    return max(3, min(20, n))


def is_longform(config: dict) -> bool:
    """True when the category targets a long video rather than a short."""
    fmt = config.get("format") or {}
    dur = fmt.get("duration_sec_range")
    if not isinstance(dur, (list, tuple)) or len(dur) != 2:
        return False
    try:
        return float(dur[1]) >= 300
    except (TypeError, ValueError):
        return False


def build_outline_prompt(category: str, config: dict, ep_num: int, genre: str) -> str:
    """Ask for the story skeleton: title, description, tags and chapters."""
    commands = config.get("commands") or {}
    channel = config.get("channel") or "War Studio"
    chapters = chapter_count(config)
    steps = config.get("structure_template") or []

    parts = [
        f"তুমি {channel} চ্যানেলের স্টোরি রাইটার।",
        f"পর্ব: {ep_num}",
        f"জনরা: {genre}",
        (commands.get("/idea") or "").strip(),
        f"গল্পটি ঠিক {chapters}টি অধ্যায়ে (chapter) ভাগ করতে হবে, যাতে পরে প্রতিটি "
        f"অধ্যায় আলাদা করে লেখা যায়।",
    ]
    if steps:
        parts.append("গল্পের কাঠামো (এই ক্রমে অনুসরণ করতে হবে):")
        for step in steps:
            parts.append(f"  {step}")
    parts += _guardrail_lines(config)
    parts.append(
        "শুধু JSON দাও (কোনো মার্কডাউন বা ব্যাকটিক নয়):\n"
        "{\n"
        '  "title": "বাংলা টাইটেল",\n'
        '  "description": "সাসপেন্স ভরা বর্ণনা",\n'
        '  "tags": ["হ্যাশট্যাগ১", "হ্যাশট্যাগ২"],\n'
        '  "chapters": [\n'
        '    {"title": "অধ্যায়ের নাম", "summary": "এই অধ্যায়ে ঠিক কী ঘটবে, ২-৩ লাইনে"}\n'
        "  ]\n"
        "}"
    )
    return "\n".join(p for p in parts if p)


def build_chapter_prompt(
    config: dict,
    title: str,
    chapters: list,
    index: int,
    previous_tail: str = "",
) -> str:
    """Ask for one chapter's narration, given the outline and the prior tail."""
    commands = config.get("commands") or {}
    channel = config.get("channel") or "War Studio"
    fmt = config.get("format") or {}
    try:
        per_chapter = int(fmt.get("words_per_chapter") or DEFAULT_WORDS_PER_CHAPTER)
    except (TypeError, ValueError):
        per_chapter = DEFAULT_WORDS_PER_CHAPTER

    summary = chapters[index].get("summary") or chapters[index].get("title") or ""
    steps = config.get("structure_template") or []

    parts = [
        f"তুমি {channel} চ্যানেলের স্টোরি রাইটার।",
        f"গল্পের শিরোনাম: {title}",
        f"এখন অধ্যায় {index + 1}/{len(chapters)} লিখতে হবে।",
        f"অধ্যায়ের সারসংক্ষেপ: {summary}",
    ]
    if steps:
        # Only the beats that belong to this chapter, so the model keeps its place.
        per = max(1, len(steps) // max(1, len(chapters)))
        lo = index * per
        hi = len(steps) if index == len(chapters) - 1 else (index + 1) * per
        slice_ = steps[lo:hi]
        if slice_:
            parts.append("এই অধ্যায়ে যে কাঠামোগুলো ব্যবহার করতে হবে:")
            for step in slice_:
                parts.append(f"  {step}")
    parts += _guardrail_lines(config)
    if previous_tail:
        parts.append(
            "আগের অধ্যায়ের শেষাংশ (এর সঙ্গে সামঞ্জস্য রেখে লিখতে হবে):\n"
            f"…{previous_tail}"
        )
    parts += [
        f"নির্দেশনা: {per_chapter} শব্দের মধ্যে লিখবে। শুধু narration টেক্সট দাও — "
        "কোনো অধ্যায়ের নাম, নম্বর বা JSON নয়। বাংলায় লিখবে।",
        "শেষ লাইনটি এমন হবে যে পরের অধ্যায়ে যাওয়ার কৌতূহল তৈরি হয়।",
    ]
    return "\n".join(p for p in parts if p)


def assemble(outline: dict, chapters: list[str]) -> dict:
    """Stitch chapter narrations into the dict run_daily.py already consumes."""
    script = "\n\n".join(c.strip() for c in chapters if c and c.strip())
    tags = [str(t).strip().lstrip("#") for t in (outline.get("tags") or []) if str(t).strip()]
    return {
        "title": str(outline.get("title") or "").strip(),
        "script": script,
        "description": str(outline.get("description") or "").strip(),
        "tags": tags,
        "chapters_written": len(chapters),
    }


def generate_longform_script(
    *,
    category: str,
    config: dict,
    ep_num: int,
    genre: str,
    generate,
) -> dict | None:
    """Generate a long-form story chapter by chapter.

    ``generate(prompt, json_mode=bool) -> str | None`` must already handle model
    fallback and retries. Returns ``None`` when the outline cannot be produced,
    so the caller can fall back to single-call generation.
    """
    outline_raw = generate(build_outline_prompt(category, config, ep_num, genre), json_mode=True)
    if not outline_raw:
        return None
    try:
        outline = json.loads(_clean_json(outline_raw))
    except (ValueError, TypeError):
        return None
    if not isinstance(outline, dict):
        return None

    chapters = outline.get("chapters")
    if not isinstance(chapters, list) or not chapters:
        return None
    # Keep only usable entries; a chapter with neither title nor summary is noise.
    chapters = [c for c in chapters if isinstance(c, dict) and (c.get("summary") or c.get("title"))]
    if not chapters:
        return None

    title = str(outline.get("title") or "").strip()
    written: list[str] = []
    tail = ""
    for i in range(len(chapters)):
        prompt = build_chapter_prompt(config, title, chapters, i, tail)
        raw = generate(prompt, json_mode=False)
        if not raw:
            print(f"[WARN] longform: chapter {i + 1}/{len(chapters)} came back empty", flush=True)
            continue
        text = raw.strip()
        # The model sometimes answers with a heading line; drop it.
        text = re.sub(r"^\s*(?:অধ্যায়|Chapter)\s*\d+\s*[:\-.–]?\s*\n", "", text, flags=re.I)
        written.append(text)
        tail = text[-TAIL_CHARS:]

    if not written:
        return None

    result = assemble(outline, written)
    result["chapters_planned"] = len(chapters)
    return result
