import os
import requests

PAGE_ID = os.getenv("FB_PAGE_ID", "1534005119794717")
ACCESS_TOKEN = os.getenv("FB_PAGE_TOKEN", "")

def _token():
    if not ACCESS_TOKEN:
        raise RuntimeError("FB_PAGE_TOKEN is empty. Source ~/meta_env.sh first.")
    return ACCESS_TOKEN

def post_text(message):
    url = f"https://graph.facebook.com/v25.0/{PAGE_ID}/feed"
    r = requests.post(url, data={"message": message, "access_token": _token()}, timeout=30)
    print("Status:", r.status_code)
    print(r.json())
    return r

def post_photo(image_path, caption=""):
    url = f"https://graph.facebook.com/v25.0/{PAGE_ID}/photos"
    with open(image_path, "rb") as img:
        r = requests.post(
            url,
            data={"caption": caption, "access_token": _token()},
            files={"source": img},
            timeout=120,
        )
    print("Status:", r.status_code)
    print(r.json())
    return r

def post_video(video_path, title="", description=""):
    url = f"https://graph.facebook.com/v25.0/{PAGE_ID}/videos"
    with open(video_path, "rb") as vid:
        import time
        for _attempt in range(1, 4):
            try:
                r = requests.post(
                url,
                data={
                "title": title,
                "description": description,
                "access_token": _token(),
                },
                files={"source": vid},
                timeout=600,
                )
                break
            except Exception as _e:
                if _attempt == 3:
                    raise
                print(f'[WARN] FB upload retry {_attempt}/3: {_e}')
                time.sleep(5 * _attempt)
    print("Status:", r.status_code)
    print(r.json())
    return r

if __name__ == "__main__":
    import glob, sys
    from pathlib import Path
    videos = sorted(glob.glob("out/*.mp4"), key=lambda x: Path(x).stat().st_mtime, reverse=True)
    video_path = sys.argv[1] if len(sys.argv) > 1 else (videos[0] if videos else "")
    if not video_path:
        raise SystemExit("No .mp4 found in out/")
    title = sys.argv[2] if len(sys.argv) > 2 else "War Studio হরর ও সাইকো সিরিজ | পর্ব 15"
    desc = sys.argv[3] if len(sys.argv) > 3 else "https://youtu.be/YS-BF8mtXVo"
    print("Uploading:", video_path)
    post_video(video_path, title=title, description=desc)
