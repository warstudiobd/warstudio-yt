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

def build_animated_stock_clip(audio_path: str, out_video: str, topic: str = "horror"):
    clips = fetch_stock_videos(f"dark {topic} shadow fog night", count=3)
    out_p = Path(out_video)
    out_p.parent.mkdir(parents=True, exist_ok=True)

    if clips:
        list_txt = out_p.parent / "stock_concat.txt"
        lines = []
        for c in clips:
            norm = out_p.parent / f"norm_{c.name}"
            cmd_norm = [
                "ffmpeg", "-y", "-stream_loop", "-1", "-i", str(c),
                "-t", "12", "-vf", "scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720,fps=24,eq=contrast=1.15:brightness=-0.06",
                "-an", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "25", "-pix_fmt", "yuv420p", str(norm)
            ]
            subprocess.run(cmd_norm, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
            if norm.exists():
                lines.append(f"file '{norm.resolve()}'")
        if lines:
            list_txt.write_text("\n".join(lines) + "\n", encoding="utf-8")
            cmd = [
                "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-stream_loop", "-1", "-i", str(list_txt),
                "-i", audio_path,
                "-vf", "zoompan=z='min(zoom+0.0008,1.15)':d=1:s=1280x720:fps=24,vignette=PI/4",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "24", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "128k", "-shortest", str(out_p)
            ]
            res = subprocess.run(cmd, check=False)
            if res.returncode == 0 and out_p.exists():
                return str(out_p)

    cmd_anim = [
        "ffmpeg", "-y",
        "-f", "lavfi", "-i", "color=c=0x07070b:s=1280x720:r=24",
        "-i", audio_path,
        "-filter_complex",
        "[0:v]split=2[base][g];"
        "[g]geq=lum='128+45*sin(X/40+T*2)*cos(Y/50-T)':cb=128:cr=128[g2];"
        "[base][g2]blend=all_mode=overlay:all_opacity=0.22,vignette=PI/3,format=yuv420p[v]",
        "-map", "[v]", "-map", "1:a",
        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "25",
        "-c:a", "aac", "-b:a", "128k", "-shortest", str(out_p)
    ]
    subprocess.run(cmd_anim, check=True)
    return str(out_p)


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
    """Read prompts/<category>_shorts.json next to this script (best effort)."""
    path = Path(__file__).resolve().parent / "prompts" / f"{category}_shorts.json"
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception as exc:  # noqa: BLE001
        print(f"[WARN] could not read category config {path.name}: {exc}", flush=True)
        return {}


CATEGORY_CONFIG = _load_category_config(CATEGORY)


def build_prompt(category: str, config: dict, ep_num: int, genre: str) -> str:
    """Compose the generation prompt, honouring a category config when present."""
    idea = (config.get("commands") or {}).get("/idea", "")
    if category != "horror" and idea:
        intro = f"তুমি {config.get('channel', 'War Studio')} চ্যানেলের স্টোরি রাইটার।"
        body = idea
    else:
        intro = "তুমি War Studio ইউটিউব চ্যানেলের প্রধান হরর ও সাইকোপ্যাথিক স্টোরি রাইটার।"
        body = "একটি গা ছমছমে, রুদ্ধশ্বাস ও মনস্তাত্ত্বিক বাংলা গল্প লেখো। শুরুতে শক্তিশালী হুক থাকবে।"
    return f"""{intro}
পর্ব: {ep_num}
জনরা: {genre}
{body}
শুধু JSON দাও:
{{
  "title": "বাংলা টাইটেল",
  "script": "সম্পূর্ণ বাংলা স্ক্রিপ্ট"
}}
"""


prompt = build_prompt(CATEGORY, CATEGORY_CONFIG, ep_num, target_genre)
print(f"[CATEGORY] {CATEGORY} (config={'yes' if CATEGORY_CONFIG else 'no'})", flush=True)

import time as _time
_model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash-lite")
for _m in dict.fromkeys(FALLBACK_MODELS):
    for _attempt in range(3):
        try:
            raw_text = gemini_generate(prompt, model=_m, json_mode=True)
            break
        except Exception as _e:
            print(f"[WARN] model={_m} attempt={_attempt+1}: {_e}", flush=True)
            if _attempt == 2:
                raw_text = None
            else:
                _time.sleep(3 * (_attempt + 1))
    if raw_text is not None:
        break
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
# Stock video/animation pipeline active (assets/ images bypassed)
bg_img = None
try:
    _c = fetch_stock_videos('dark horror shadow fog night', count=3)
    if _c: bg_img = str(_c[0])
except Exception: pass
if not bg_img:
    _a = [f for f in (BASE_DIR/'assets').glob('*') if f.suffix.lower() in {'.jpg','.jpeg','.png','.webp'}]
    bg_img = str(_a[0]) if _a else ''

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
if bg_img and Path(bg_img).suffix.lower() in {'.mp4','.mov','.webm','.mkv'}:
    subprocess.run(['ffmpeg','-y','-stream_loop','-1','-i',str(bg_img),'-i',str(_aud),'-vf','scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720,fps=24,format=yuv420p','-c:v','libx264','-preset','veryfast','-crf','24','-c:a','aac','-b:a','128k','-map','0:v:0','-map','1:a:0','-t',str(_aud_dur),'-shortest','-movflags','+faststart',str(mp4_path)], check=True)
elif bg_img and Path(bg_img).exists():
    subprocess.run(['ffmpeg','-y','-loop','1','-i',str(bg_img),'-i',str(_aud),'-vf',"scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720,zoompan=z='min(zoom+0.0006,1.12)':d=1:s=1280x720:fps=24,format=yuv420p",'-c:v','libx264','-tune','stillimage','-c:a','aac','-b:a','128k','-pix_fmt','yuv420p','-map','0:v:0','-map','1:a:0','-t',str(_aud_dur),'-shortest','-movflags','+faststart',str(mp4_path)], check=True)
else:
    build_animated_stock_clip(str(_aud), str(mp4_path), topic='horror')

if CATEGORY != "horror":
    tags = f"kids,family_friendly,{CATEGORY},story,warstudio,ep_{ep_num},{target_genre}"
else:
    tags = f"bangla_horror,psychopath,story,warstudio,ep_{ep_num},{target_genre}"
if CATEGORY != "horror":
    desc = f"{CATEGORY_CONFIG.get('channel', 'War Studio')} | পর্ব {ep_num}\n\n{script_text}"
else:
    desc = f"War Studio হরর ও সাইকো সিরিজ | পর্ব {ep_num}\n\n{script_text}"

yt_ok = False
try:
    subprocess.run([
        "python", str(BASE_DIR / "upload.py"),
        str(mp4_path), title, "unlisted",
        "--description", desc,
        "--tags", tags,
    ], check=True)
    yt_ok = True
except subprocess.CalledProcessError as e:
    print(f"[WARN] YouTube upload failed (continuing): {e}", flush=True)

fb_ok = False
if os.getenv("ENABLE_UPLOADS") == "1":
    try:
        import contextlib
        from fb_post import post_video
        with open(BASE_DIR / "fb_cron.log", "a", encoding="utf-8") as logf:
            with contextlib.redirect_stdout(logf), contextlib.redirect_stderr(logf):
                resp = post_video(str(mp4_path), title=title, description=desc)
        fb_ok = getattr(resp, "status_code", 200) in (200, 201)
    except Exception as e:
        print(f"[WARN] FB upload failed: {e}", flush=True)

if not (yt_ok or fb_ok):
    print("[WARN] Both YT and FB uploads failed; skipping DB progress increment.", flush=True)

if yt_ok or fb_ok:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "UPDATE progress SET episode=?, genre=?, category=?, last_updated=? WHERE id=1",
            (ep_num + 1, target_genre, CATEGORY, datetime.now().isoformat()),
        )
        conn.commit()

print(f"Episode {ep_num} ({target_genre}) done!")

try:
    from fallback_chain import resolve_fallback_plan as _resolve_fb
    _resolve_fb(locals().get('topic', 'daily'), BASE_DIR / 'out')
except Exception as _e:
    print(f'[WARN] fallback_chain skipped: {_e}')
