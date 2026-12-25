import json
import os
import sqlite3
import os
import os
import subprocess
from pathlib import Path

GEMINI_MODEL_CHAIN = list(dict.fromkeys([
    m.strip() for m in [
        os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
        "gemini-2.5-flash",
        "gemini-2.5-flash-lite",
        "gemini-2.0-flash",
        "gemini-2.0-flash-lite",
    ] if m and m.strip()
]))


def generate_script_multi_provider(prompt: str, gemini_key: str = "", timeout: int = 45) -> str:
    import urllib.request, json

    if gemini_key:
        try:
            return generate_with_fallback(prompt, gemini_key, timeout=timeout)
        except Exception as e:
            print(f"[AI FALLBACK] Gemini chain exhausted ({e}), trying Groq...")

    groq_key = os.getenv("GROQ_API_KEY", "").strip()
    if groq_key and not groq_key.startswith("YOUR_"):
        for gmodel in ("llama-3.3-70b-versatile", "llama-3.1-8b-instant"):
            try:
                req = urllib.request.Request(
                    "https://api.groq.com/openai/v1/chat/completions",
                    data=json.dumps({
                        "model": gmodel,
                        "messages": [{"role": "user", "content": prompt}],
                        "temperature": 0.8,
                    }).encode("utf-8"),
                    headers={
                        "Content-Type": "application/json",
                        "Authorization": f"Bearer {groq_key}",
                    },
                )
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                txt = (((data.get("choices") or [{}])[0].get("message") or {}).get("content") or "").strip()
                if txt:
                    print(f"[AI] Used Groq model: {gmodel}")
                    return txt
            except Exception as e:
                print(f"[AI FALLBACK] Groq {gmodel} failed ({e})")

    or_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if or_key and not or_key.startswith("YOUR_"):
        for omodel in ("meta-llama/llama-3.3-70b-instruct:free", "google/gemini-2.0-flash-exp:free", "openrouter/free"):
            try:
                req = urllib.request.Request(
                    "https://openrouter.ai/api/v1/chat/completions",
                    data=json.dumps({
                        "model": omodel,
                        "messages": [{"role": "user", "content": prompt}],
                    }).encode("utf-8"),
                    headers={
                        "Content-Type": "application/json",
                        "Authorization": f"Bearer {or_key}",
                        "HTTP-Referer": "https://warstudio.site",
                        "X-Title": "WarStudio Horror Pipeline",
                    },
                )
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                txt = (((data.get("choices") or [{}])[0].get("message") or {}).get("content") or "").strip()
                if txt:
                    print(f"[AI] Used OpenRouter model: {omodel}")
                    return txt
            except Exception as e:
                print(f"[AI FALLBACK] OpenRouter {omodel} failed ({e})")

    raise RuntimeError("All AI providers (Gemini, Groq, OpenRouter) failed.")

def generate_with_fallback(prompt: str, api_key: str, timeout: int = 45) -> str:
    import urllib.request, urllib.error, json
    last_err = None
    for model in GEMINI_MODEL_CHAIN:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        payload = json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode("utf-8")
        req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            cands = data.get("candidates") or []
            parts = ((cands[0].get("content") or {}).get("parts") or []) if cands else []
            text = "".join(x.get("text", "") for x in parts if isinstance(x, dict)).strip()
            if text:
                print(f"[AI] Used model: {model}")
                return text
            last_err = RuntimeError(f"Empty response from {model}")
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", errors="ignore")
            last_err = RuntimeError(f"{model} HTTP {e.code}: {body[:180]}")
            print(f"[AI FALLBACK] {model} failed (HTTP {e.code}), switching next...")
        except Exception as e:
            last_err = e
            print(f"[AI FALLBACK] {model} failed ({e}), switching next...")
    raise RuntimeError(f"All Gemini models failed: {last_err}")

import json, random, urllib.parse, urllib.request

STOCK_VIDEO_DIR = Path("stock_videos")

def fetch_stock_videos(query: str, count: int = 3):
    STOCK_VIDEO_DIR.mkdir(parents=True, exist_ok=True)
    existing = sorted(STOCK_VIDEO_DIR.glob("*.mp4"))
    pexels_key = os.getenv("PEXELS_API_KEY", "").strip()
    pixabay_key = os.getenv("PIXABAY_API_KEY", "").strip()
    downloaded = []

    if pexels_key:
        try:
            url = "https://api.pexels.com/videos/search?" + urllib.parse.urlencode({
                "query": query, "per_page": max(count, 3), "orientation": "landscape"
            })
            req = urllib.request.Request(url, headers={"Authorization": pexels_key})
            with urllib.request.urlopen(req, timeout=25) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            for i, vid in enumerate(data.get("videos", [])[:count]):
                files = vid.get("video_files", [])
                best = sorted(files, key=lambda f: abs((f.get("width") or 1280) - 1280))[0] if files else None
                if best and best.get("link"):
                    out_f = STOCK_VIDEO_DIR / f"pexels_{vid.get('id', i)}.mp4"
                    if not out_f.exists():
                        urllib.request.urlretrieve(best["link"], out_f)
                    downloaded.append(out_f)
        except Exception as e:
            print(f"[WARN] Pexels fetch failed: {e}")

    if not downloaded and existing:
        return existing[:count]
    if not downloaded and pixabay_key:
        try:
            url = "https://pixabay.com/api/videos/?" + urllib.parse.urlencode({
                "key": pixabay_key, "q": query, "per_page": max(count, 3)
            })
            req = urllib.request.Request(
                url,
                headers={
                    "User-Agent": "Mozilla/5.0 (Linux; Android 14) WarStudioYT/1.0",
                    "Accept": "application/json",
                },
            )
            with urllib.request.urlopen(req, timeout=25) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            for i, hit in enumerate(data.get("hits", [])[:count]):
                mp4 = (hit.get("videos") or {}).get("medium") or (hit.get("videos") or {}).get("large")
                if mp4 and mp4.get("url"):
                    out_f = STOCK_VIDEO_DIR / f"pixabay_{hit.get('id', i)}.mp4"
                    if not out_f.exists():
                        urllib.request.urlretrieve(mp4["url"], out_f)
                    downloaded.append(out_f)
        except Exception as e:
            print(f"[WARN] Pixabay fetch failed: {e}")

    if downloaded:
        return downloaded
    if existing:
        random.shuffle(existing)
        return existing[:count]
    # Secondary fallback: reuse any rendered mp4 in out/ or sample assets from fallbacks/
    alt_videos = sorted(Path("out").glob("video_*.mp4"))
    if alt_videos:
        random.shuffle(alt_videos)
        return alt_videos[:count]
    try:
        from fallback_chain import resolve_fallback_plan
        resolve_fallback_plan(query, Path("out"))
    except Exception:
        pass
    return []

FALLBACK_MODELS = (
    os.getenv("GEMINI_MODEL", "gemini-2.5-flash-lite"),
    "gemini-2.5-flash",
    "gemini-2.0-flash",
)
HOOK_PROMPT_PREFIX = (
    "First 5 seconds must be a gripping Bangla horror/mystery hook question "
    "with human tension, followed by a concise, emotional story.\n"
)

from datetime import datetime
from pathlib import Path
from gemini_rest import gemini_generate, load_env
load_env()

BASE_DIR = Path.home() / "warstudio_yt"
DB_PATH = BASE_DIR / "series_progress.db"
OUT_DIR = BASE_DIR / "out"

# Runtime data (out/, token.json, the progress DB) lives under BASE_DIR, which
# is what the CI workflow writes to. Code lives next to this script — in CI the
# checkout is $GITHUB_WORKSPACE, not ~/warstudio_yt, so BASE_DIR must not be
# used to locate upload.py or the YouTube upload can never run.
SCRIPT_DIR = Path(__file__).resolve().parent
OUT_DIR.mkdir(parents=True, exist_ok=True)


def cleanup_old_renders(hours: float | None = None) -> None:
    """Delete rendered artifacts older than the retention window.

    Each run renders ``out/video_*.mp4`` + ``out/voice_*.mp3`` and uploads the
    video at the end; leaving them forever fills up storage. By default every
    file older than 24h is removed, so the previous day's rendered + uploaded
    video is deleted the next day. Override with the KEEP_RENDER_HOURS env var
    (set to 0 to disable).
    """
    import time

    if hours is None:
        try:
            hours = float(os.getenv("KEEP_RENDER_HOURS", "24"))
        except ValueError:
            hours = 24.0
    if hours <= 0:
        return

    # Never delete a file that is still waiting in the upload retry queue.
    queued: set[str] = set()
    q = OUT_DIR / "pending_uploads.jsonl"
    if q.exists():
        try:
            for line in q.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if not line:
                    continue
                for arg in (json.loads(line) or {}).get("args") or []:
                    queued.add(str(Path(arg).resolve()))
        except Exception as e:  # noqa: BLE001
            print(f"[WARN] cleanup: could not read pending queue: {e}", flush=True)

    cutoff = time.time() - hours * 3600
    removed = 0
    for pattern in ("video_*.mp4", "voice_*.mp3"):
        for f in OUT_DIR.glob(pattern):
            try:
                if not f.is_file():
                    continue
                if str(f.resolve()) in queued:
                    continue
                if f.stat().st_mtime < cutoff:
                    f.unlink()
                    removed += 1
                    print(f"[CLEANUP] removed old render: {f.name}", flush=True)
            except Exception as e:  # noqa: BLE001
                print(f"[WARN] cleanup: could not remove {f}: {e}", flush=True)
    if removed:
        print(f"[CLEANUP] removed {removed} render file(s) older than {hours:g}h", flush=True)


cleanup_old_renders()

API_KEY = os.environ.get("GEMINI_API_KEY")
if not API_KEY:
    raise RuntimeError("GEMINI_API_KEY সেট করা নেই।")



def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS progress (
                id INTEGER PRIMARY KEY,
                episode INTEGER NOT NULL,
                genre TEXT NOT NULL,
                last_updated TEXT NOT NULL
            )
        """)
        # Category support: add the column on databases created before it existed.
        try:
            conn.execute("ALTER TABLE progress ADD COLUMN category TEXT NOT NULL DEFAULT 'horror'")
        except sqlite3.OperationalError:
            pass  # column already present
        row = conn.execute("SELECT episode FROM progress WHERE id=1").fetchone()
        if not row:
            conn.execute(
                "INSERT INTO progress (id, episode, genre, last_updated) VALUES (1, 1, 'horror', ?)",
                (datetime.now().isoformat(),),
            )
            conn.commit()

init_db()

with sqlite3.connect(DB_PATH) as conn:
    ep_num, _ = conn.execute("SELECT episode, genre FROM progress WHERE id=1").fetchone()

genres = ["horror", "horror", "psychopath", "horror", "thriller", "psychopath"]
target_genre = genres[(ep_num - 1) % len(genres)]

# --- Category support -------------------------------------------------------
# CATEGORY selects which prompt config drives generation. "horror" (default)
# keeps the original prompt; any other category loads prompts/<category>_shorts.json
# when present. The render/upload path below is unchanged — category only
# influences the prompt text and the metadata tags.
CATEGORY = (os.getenv("CATEGORY") or "horror").strip().lower() or "horror"


def _load_category_config(category: str) -> dict:
    """Read the category config next to this script (best effort).

    Both naming styles are accepted — ``prompts/<category>.json`` first, then
    ``prompts/<category>_shorts.json`` — because long-form categories are not
    shorts and should not need the suffix to be found.
    """
    prompts_dir = Path(__file__).resolve().parent / "prompts"
    for name in (f"{category}.json", f"{category}_shorts.json"):
        path = prompts_dir / name
        if not path.exists():
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
            print(f"[WARN] category config {name} is not a JSON object", flush=True)
            return {}
        except Exception as exc:  # noqa: BLE001
            print(f"[WARN] could not read category config {path.name}: {exc}", flush=True)
            return {}
    return {}


CATEGORY_CONFIG = _load_category_config(CATEGORY)


def build_prompt(category: str, config: dict, ep_num: int, genre: str) -> str:
    """Compose the generation prompt, honouring a category config when present.

    A config may carry ``format`` (duration + word budget), ``structure_template``
    (the narrative beats) and ``commands``. When a config exists it drives the
    prompt for *every* category — including ``horror``, which now renders a
    long-form story instead of a single short beat.
    """
    commands = config.get("commands") or {}
    idea = (commands.get("/idea") or "").strip()
    channel = config.get("channel") or "War Studio"

    if idea:
        intro = f"তুমি {channel} চ্যানেলের স্টোরি রাইটার।"
        body = idea
    else:
        intro = "তুমি War Studio ইউটিউব চ্যানেলের প্রধান হরর ও সাইকোপ্যাথিক স্টোরি রাইটার।"
        body = "একটি গা ছমছমে, রুদ্ধশ্বাস ও মনস্তাত্ত্বিক বাংলা গল্প লেখো। শুরুতে শক্তিশালী হুক থাকবে।"

    parts = [intro, f"পর্ব: {ep_num}", f"জনরা: {genre}", body]

    # Duration and word budget decide the rendered length, because the video is
    # muxed to the narration's own duration.
    fmt = config.get("format") or {}
    dur = fmt.get("duration_sec_range")
    words = fmt.get("target_words")
    if isinstance(dur, (list, tuple)) and len(dur) == 2:
        parts.append(f"টার্গেট দৈর্ঘ্য: {dur[0]}-{dur[1]} সেকেন্ড।")
    if isinstance(words, (list, tuple)) and len(words) == 2:
        parts.append(f"স্ক্রিপ্টের শব্দসংখ্যা: {words[0]}-{words[1]} শব্দ (এই সীমার মধ্যে থাকতে হবে)।")
    if fmt.get("tone"):
        parts.append(f"টোন: {fmt['tone']}।")

    # Narrative beats — the structure the reference videos prove works.
    steps = config.get("structure_template")
    if isinstance(steps, list) and steps:
        parts.append("গল্পের কাঠামো (এই ক্রমে অনুসরণ করতে হবে):")
        for step in steps:
            parts.append(f"  {step}")

    # Hard content rules. These are what keep a kids channel from producing a
    # ghost story, so they are stated plainly rather than left to inference.
    guardrails = config.get("guardrails")
    if isinstance(guardrails, list) and guardrails:
        parts.append("কঠোর নিয়ম (এগুলো ভঙ্গ করা যাবে না):")
        for rule in guardrails:
            parts.append(f"  - {rule}")

    # Description + hashtags arrive in the same call, so the upload metadata is
    # ready the moment the render finishes.
    if commands.get("/description"):
        parts.append(f"ডেসক্রিপশন: {commands['/description']}")
    tags = config.get("hashtags")
    if isinstance(tags, list) and tags:
        parts.append("হ্যাশট্যাগ (এগুলো ব্যবহার করো): " + " ".join(f"#{str(t).lstrip('#')}" for t in tags))

    parts.append(
        "শুধু JSON দাও (কোনো মার্কডাউন বা ব্যাকটিক নয়):\n"
        '{\n'
        '  "title": "বাংলা টাইটেল",\n'
        '  "script": "সম্পূর্ণ বাংলা স্ক্রিপ্ট",\n'
        '  "description": "সাসপেন্স ভরা বর্ণনা",\n'
        '  "tags": ["হ্যাশট্যাগ১", "হ্যাশট্যাগ২"]\n'
        '}'
    )
    return "\n".join(parts)


prompt = build_prompt(CATEGORY, CATEGORY_CONFIG, ep_num, target_genre)
print(f"[CATEGORY] {CATEGORY} (config={'yes' if CATEGORY_CONFIG else 'no'})", flush=True)

import time as _time
import longform as _longform


def generate_text(prompt: str, *, json_mode: bool = False):
    """Call Gemini across the fallback model list. Returns None if all fail."""
    for _m in dict.fromkeys(FALLBACK_MODELS):
        for _attempt in range(3):
            try:
                return gemini_generate(prompt, model=_m, json_mode=json_mode)
            except Exception as _e:
                print(f"[WARN] model={_m} attempt={_attempt+1}: {_e}", flush=True)
                if _attempt < 2:
                    _time.sleep(3 * (_attempt + 1))
    return None


data = None
if _longform.is_longform(CATEGORY_CONFIG):
    # A 10-20 minute narration is 1500-3000 words — far more than one call
    # returns reliably, so the story is built as an outline plus one call per
    # chapter. Shorts keep the single-call path below.
    try:
        data = _longform.generate_longform_script(
            category=CATEGORY, config=CATEGORY_CONFIG, ep_num=ep_num,
            genre=target_genre, generate=generate_text,
        )
    except Exception as _lf_err:  # noqa: BLE001
        print(f"[WARN] longform generation failed, retrying as a single call: {_lf_err}", flush=True)
    if data:
        words = len(str(data.get("script", "")).split())
        print(
            f"[LONGFORM] {data.get('chapters_written')}/{data.get('chapters_planned')} chapters, "
            f"{words} words",
            flush=True,
        )
        # GitHub Actions turns this into an annotation, so the outcome is
        # readable from the run summary without downloading the logs.
        print(
            f"::notice title=Longform::{data.get('chapters_written')}/"
            f"{data.get('chapters_planned')} chapters, {words} words",
            flush=True,
        )
    else:
        print("::notice title=Longform::chapter generation failed — fell back to a single call", flush=True)

if data is None:
    raw_text = generate_text(prompt, json_mode=True)
    if raw_text is None:
        try:
            import re
            from llm_fallback import generate_script_fallback
            _fb_prompt = (
                "Return ONLY valid JSON (no markdown) with keys: "
                "title, hook, narration, description, tags (list of 5 strings), scene_query. "
                "Topic: dark Bangla horror/psychological thriller short episode."
            )
            _fb_txt = generate_script_fallback(_fb_prompt)
            _fb_txt = re.sub(r"^```(?:json)?\s*|\s*```$", "", _fb_txt.strip(), flags=re.I)
            json.loads(_fb_txt)
            raw_text = _fb_txt
            print("[INFO] Used llm_fallback (OpenRouter/Groq) for script generation")
        except Exception as _fb_err:
            raise RuntimeError(f"Gemini and llm_fallback both failed: {_fb_err}")
    data = json.loads(raw_text)
if not isinstance(data, dict):
    data = {}
if "script" not in data or not str(data.get("script") or "").strip():
    data["script"] = (
        str(data.get("narration") or data.get("hook") or data.get("title") or "").strip()
        or "রাতের অন্ধকারে পুরোনো বাড়ির সিঁড়িতে অচেনা পায়ের শব্দ শোনা যায়।"
    )
data.setdefault("title", "অন্ধকারের ফিসফাস | WarStudio Horror")
data.setdefault("hook", data["script"][:120])
data.setdefault("description", data["script"])
if not isinstance(data.get("tags"), list) or not data["tags"]:
    data["tags"] = ["bangla horror", "thriller", "short film", "mystery", "warstudio"]
data.setdefault("scene_query", "dark fog night forest")

stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
title = f"পর্ব {ep_num}: {data['title']}"
script_text = data["script"]

mp3_path = OUT_DIR / f"voice_{stamp}.mp3"
mp4_path = OUT_DIR / f"video_{stamp}.mp4"

def _synth_chunks(text: str, out_mp3: Path, voice: str = "bn-BD-PradeepNeural") -> None:
    import asyncio, re, tempfile, time
    parts = [s.strip() for s in re.split(r'(?<=[।.!?؟\n])\s+', text) if s.strip()]
    chunks, cur = [], ""
    for part in parts:
        if len(cur) + len(part) + 1 <= 200:
            cur = f"{cur} {part}".strip()
        else:
            if cur:
                chunks.append(cur)
            cur = part
    if cur:
        chunks.append(cur)
    if not chunks:
        chunks = [text]

    with tempfile.TemporaryDirectory() as td:
        segs = []
        for i, ch in enumerate(chunks):
            seg = Path(td) / f"seg_{i}.mp3"
            ok = False
            for attempt in range(4):
                r = subprocess.run(
                    ["edge-tts", "--voice", voice, "--text", ch, "--write-media", str(seg)],
                    capture_output=True, text=True,
                )
                if r.returncode == 0 and seg.exists() and seg.stat().st_size > 1024:
                    ok = True
                    break
                time.sleep(2 * (attempt + 1))
            if not ok:
                from tts_fallback import synth_with_retry
                asyncio.run(synth_with_retry(ch, seg, preferred_voice=voice))
            segs.append(seg)

        if len(segs) == 1:
            out_mp3.write_bytes(segs[0].read_bytes())
        else:
            lst = Path(td) / "concat.txt"
            lst.write_text("\n".join(f"file '{s}'" for s in segs), encoding="utf-8")
            subprocess.run(
                ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(out_mp3)],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )

_synth_chunks(script_text, mp3_path, voice="bn-BD-PradeepNeural")

vf_args = []
font_path = "/system/fonts/NotoSansBengali-Regular.ttf"
if os.path.exists(font_path):
    vf_args = [
        "-vf",
        f"drawtext=fontfile={font_path}:text='WAR STUDIO':x=(w-text_w)/2:y=(h-text_h)/2:fontsize=24:fontcolor=white@0.05",
    ]


import random
import visuals

# Category-aware background. Stock footage is preferred when a Pexels/Pixabay
# API key is configured; otherwise visuals.build_background() renders a
# procedural animated clip (or an Agnes AI clip when AGNES_API_KEY is set).
# The old assets/ photo fallback is gone — it produced a static or near-black
# video and is no longer needed now that visuals are generated.
bg_video = None
try:
    _c = fetch_stock_videos(visuals.stock_query_for(CATEGORY), count=3)
    if _c:
        bg_video = str(_c[0])
except Exception:
    pass

_aud = locals().get('mp3_path') or locals().get('voice_path') or locals().get('audio_path') or locals().get('preferred_voice') or next(iter(sorted((BASE_DIR/'out').glob('voice_*.mp3'), reverse=True)), '')

def _probe_duration(path_str, default=60.0):
    try:
        import subprocess as _sp
        out = _sp.check_output([
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=nw=1:nk=1", str(path_str)
        ], text=True, timeout=15).strip()
        val = float(out)
        return val if val > 0 else default
    except Exception:
        return default

_aud_dur = _probe_duration(_aud)
if bg_video and Path(bg_video).suffix.lower() in {'.mp4','.mov','.webm','.mkv'}:
    subprocess.run(['ffmpeg','-y','-stream_loop','-1','-i',str(bg_video),'-i',str(_aud),'-vf','scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720,fps=24,format=yuv420p','-c:v','libx264','-preset','veryfast','-crf','24','-c:a','aac','-b:a','128k','-map','0:v:0','-map','1:a:0','-t',str(_aud_dur),'-shortest','-movflags','+faststart',str(mp4_path)], check=True)
else:
    # Always render a visible animated background — never a black frame.
    # The background is an intermediate file: it lives in a temp dir and is
    # removed after muxing, so only video_*.mp4 stays in out/ and the CI
    # artifact does not carry a duplicate of the same footage.
    import tempfile as _tempfile
    with _tempfile.TemporaryDirectory(prefix="warstudio_bg_") as _bgdir:
        _bg = visuals.build_background(
            CATEGORY, _aud_dur, Path(_bgdir) / "bg.mp4",
            ai_prompt=visuals.ai_prompt_for(CATEGORY),
        )
        subprocess.run(['ffmpeg','-y','-i',str(_bg),'-i',str(_aud),'-c:v','copy','-c:a','aac','-b:a','128k','-shortest','-movflags','+faststart',str(mp4_path)], check=True)

# ── Metadata: description, hashtags, thumbnail ─────────────────────────────
import bundle as _bundle

# The generator now returns a real description and hashtag list; fall back to
# the category config, then to a sane default.
llm_desc = str(data.get("description") or "").strip()
llm_tags = [str(t).strip().lstrip("#") for t in (data.get("tags") or []) if str(t).strip()]
config_tags = [str(t).strip().lstrip("#") for t in (CATEGORY_CONFIG.get("hashtags") or []) if str(t).strip()]
hashtags = list(dict.fromkeys(llm_tags or config_tags)) or ["warstudio", "bangla"]
hashtag_line = " ".join(f"#{h}" for h in hashtags)

if CATEGORY != "horror":
    header = f"{CATEGORY_CONFIG.get('channel', 'War Studio')} | পর্ব {ep_num}"
else:
    header = f"War Studio হরর ও সাইকো সিরিজ | পর্ব {ep_num}"

desc = f"{header}\n\n{llm_desc or script_text}\n\n{hashtag_line}"
tags = ",".join(hashtags[:15])

# Thumbnail: rendered from this episode's own title, so a manual upload has one.
thumb_path = OUT_DIR / f"thumb_{stamp}.jpg"
thumb_ok = False
try:
    import thumbnail as _thumbnail
    _vertical = CATEGORY != "horror"
    thumb_ok = bool(_thumbnail.build_thumbnail(
        title, CATEGORY, thumb_path,
        width=1080 if _vertical else 1280,
        height=1920 if _vertical else 720,
        episode=ep_num,
    ))
except Exception as _thumb_err:  # noqa: BLE001
    print(f"[WARN] thumbnail skipped: {_thumb_err}", flush=True)

yt_ok, yt_detail = False, ""
try:
    _yt_cmd = [
        "python", str(SCRIPT_DIR / "upload.py"),
        str(mp4_path), title, "unlisted",
        "--description", desc,
        "--tags", tags,
    ]
    if thumb_ok:
        _yt_cmd += ["--thumbnail", str(thumb_path)]
    _yt = subprocess.run(_yt_cmd, capture_output=True, text=True, timeout=3600)
    if _yt.returncode == 0:
        yt_ok, yt_detail = True, "আপলোড সম্পন্ন"
    else:
        # Keep only the line that explains the failure, not the whole traceback.
        yt_detail = "আপলোড ব্যর্থ: " + _bundle.short_reason(_yt.stderr or _yt.stdout)
        print(f"[WARN] YouTube {yt_detail}", flush=True)
except Exception as e:  # noqa: BLE001
    yt_detail = f"আপলোড ব্যর্থ: {e}"
    print(f"[WARN] YouTube {yt_detail}", flush=True)

fb_ok, fb_detail = False, ""
if os.getenv("ENABLE_UPLOADS") == "1":
    try:
        import contextlib
        from fb_post import post_video
        with open(BASE_DIR / "fb_cron.log", "a", encoding="utf-8") as logf:
            with contextlib.redirect_stdout(logf), contextlib.redirect_stderr(logf):
                resp = post_video(str(mp4_path), title=title, description=desc)
        fb_ok = getattr(resp, "status_code", 200) in (200, 201)
        fb_detail = "আপলোড সম্পন্ন" if fb_ok else f"আপলোড ব্যর্থ (HTTP {getattr(resp, 'status_code', '?')})"
    except Exception as e:  # noqa: BLE001
        fb_detail = f"আপলোড ব্যর্থ: {e}"
        print(f"[WARN] Facebook {fb_detail}", flush=True)
else:
    fb_detail = "নিষ্ক্রিয় — ENABLE_UPLOADS=1 সেট করা নেই"

# ── Manual-upload bundle + report ──────────────────────────────────────────
# Whatever the outcome the episode is never lost: the video, thumbnail, title,
# description and hashtags are written to ``out/`` so a human can upload by
# hand when automation could not, plus a report saying exactly where it went.
report = _bundle.build_report(
    episode=ep_num, category=CATEGORY, genre=target_genre, stamp=stamp,
    video_file=mp4_path.name,
    thumbnail_file=thumb_path.name if thumb_ok else None,
    title=title,
    generated_at=datetime.now().isoformat(),
    youtube_ok=yt_ok, youtube_detail=yt_detail,
    facebook_ok=fb_ok, facebook_detail=fb_detail,
    duration_sec=_aud_dur,
    word_count=len(script_text.split()),
)

bundle_written = _bundle.write_bundle(
    OUT_DIR, stamp,
    title=title,
    description=desc,
    hashtags=[f"#{h}" for h in hashtags],
    report=report,
)
bundle_ok = "report" in bundle_written
if not bundle_ok:
    print("[WARN] manual bundle write failed — the episode may not be recoverable", flush=True)

print(_bundle.format_summary(report), flush=True)

# Advance the episode counter whenever the episode is safely on disk. A failed
# upload must not loop the same episode number forever, but it must also never
# silently drop an episode — the bundle above is the safety net.
advance_on_failure = os.getenv("ADVANCE_ON_UPLOAD_FAILURE", "1") != "0"
should_advance = yt_ok or fb_ok or (advance_on_failure and bundle_ok)

if should_advance:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "UPDATE progress SET episode=?, genre=?, category=?, last_updated=? WHERE id=1",
            (ep_num + 1, target_genre, CATEGORY, datetime.now().isoformat()),
        )
        conn.commit()
    if not (yt_ok or fb_ok):
        print(f"[INFO] আপলোড ব্যর্থ, তবে ম্যানুয়াল বান্ডল তৈরি হয়েছে — পর্ব {ep_num + 1} এ এগিয়ে যাচ্ছে।", flush=True)
else:
    print("[WARN] Both YT and FB uploads failed and no bundle was written; skipping DB progress increment.", flush=True)

print(f"Episode {ep_num} ({target_genre}) done!")

try:
    from fallback_chain import resolve_fallback_plan as _resolve_fb
    _resolve_fb(locals().get('topic', 'daily'), BASE_DIR / 'out')
except Exception as _e:
    print(f'[WARN] fallback_chain skipped: {_e}')
