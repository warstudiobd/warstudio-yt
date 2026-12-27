import json
import os
import time
from pathlib import Path
import requests

BASE_URL = os.getenv("FREE_AI_BASE_URL", "https://free.ai")
API_KEY = os.getenv("FREE_AI_API_KEY", "")
HEADERS = {"Authorization": f"Bearer {API_KEY}"} if API_KEY else {}

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "out"
OUT.mkdir(parents=True, exist_ok=True)


def post_json(path: str, payload: dict) -> dict:
    r = requests.post(f"{BASE_URL}{path}", json=payload, headers=HEADERS, timeout=120)
    r.raise_for_status()
    return r.json()


def poll_job(job_id: str, timeout_s: int = 300) -> dict:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        r = requests.get(f"{BASE_URL}/v1/status/{job_id}/", headers=HEADERS, timeout=60)
        r.raise_for_status()
        data = r.json()
        status = str(data.get("status", "")).lower()
        if status in {"completed", "succeeded", "done"}:
            return data
        if status in {"failed", "error"}:
            raise RuntimeError(f"Job {job_id} failed: {data}")
        time.sleep(5)
    raise TimeoutError(f"Job {job_id} timed out")


def download_if_url(val, dest: Path):
    if isinstance(val, str) and val.startswith("http"):
        r = requests.get(val, timeout=120)
        r.raise_for_status()
        dest.write_bytes(r.content)


def main():
    chars = json.loads((ROOT / "characters.json").read_text(encoding="utf-8"))

    lines = [
        {"char": "alu", "text": "জানিস, রান্নাঘরের আসল হিরো কে? অবশ্যই আমি!"},
        {"char": "pyaj", "text": "ভুল! আমি ছাড়া তরকারিতে গন্ধই আসে না। তুই তো শুধু সেদ্ধ হস!"},
        {"char": "alu", "text": "চুপ কর, তোর কাছে গেলেই সবার চোখ দিয়ে পানি পড়ে!"},
    ]

    manifest = {"lines": []}
    char_images = {}

    for i, item in enumerate(lines, start=1):
        cname = item["char"]
        cfg = chars[cname]

        if cname not in char_images:
            img_res = post_json("/v1/image/generate/", {
                "prompt": cfg["prompt"],
                "aspect_ratio": "9:16",
            })
            img_path = OUT / f"char_{cname}.png"
            url = img_res.get("url") or img_res.get("image_url")
            if url:
                download_if_url(url, img_path)
            elif img_res.get("job_id"):
                done = poll_job(img_res["job_id"])
                download_if_url(done.get("url") or done.get("output_url"), img_path)
            char_images[cname] = str(img_path)

        tts_res = post_json("/v1/tts/", {
            "text": item["text"],
            "model": cfg.get("voice_model", "kokoro"),
            "speed": cfg.get("speed", 1.0),
            "pitch": cfg.get("pitch", 0),
            "format": "wav",
        })
        wav_path = OUT / f"voice_{i}.wav"
        if tts_res.get("url") or tts_res.get("audio_url"):
            download_if_url(tts_res.get("url") or tts_res.get("audio_url"), wav_path)

        vid_res = post_json("/v1/video/generate/", {
            "prompt": f"{cfg['prompt']}, talking comedy expression, slight head movement",
            "image_url": char_res_url if (char_res_url := "") else None,
            "duration": 4,
        })
        clip_path = OUT / f"clip_{i}.mp4"
        if vid_res.get("job_id"):
            done = poll_job(vid_res["job_id"])
            vurl = done.get("url") or done.get("video_url") or done.get("output_url")
            if vurl:
                download_if_url(vurl, clip_path)
        elif vid_res.get("url") or vid_res.get("video_url"):
            download_if_url(vid_res.get("url") or vid_res.get("video_url"), clip_path)

        manifest["lines"].append({
            "index": i,
            "char": cname,
            "text": item["text"],
            "image": char_images[cname],
            "audio": str(wav_path),
            "clip": str(clip_path),
        })

    music_path = OUT / "bgm.mp3"
    try:
        m_res = post_json("/v1/music/generate/", {
            "prompt": "upbeat light cartoon comedy marimba background loop, no vocals",
            "duration": 15,
        })
        if m_res.get("url") or m_res.get("audio_url"):
            download_if_url(m_res.get("url") or m_res.get("audio_url"), music_path)
            manifest["music"] = str(music_path)
    except Exception as e:
        manifest["music_error"] = str(e)

    (OUT / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print("Saved manifest.json")


if __name__ == "__main__":
    main()
