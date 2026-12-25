import json
import os
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from gemini_rest import generate_gemini_json
from yt_rest_auth import get_access_token


@dataclass
class VideoPlan:
    format_type: Literal["shorts", "long"]
    title_bn: str
    description_bn: str
    tags: list[str]
    script_bn: str
    visual_prompt: str
    publish_at_iso: str | None = None


def generate_warstudio_plan(topic: str, format_type: Literal["shorts", "long"]) -> VideoPlan:
    schema = {
        "type": "OBJECT",
        "properties": {
            "title_bn": {"type": "STRING"},
            "description_bn": {"type": "STRING"},
            "tags": {"type": "ARRAY", "items": {"type": "STRING"}},
            "script_bn": {"type": "STRING"},
            "visual_prompt": {"type": "STRING"},
        },
        "required": ["title_bn", "description_bn", "tags", "script_bn", "visual_prompt"],
    }

    length_hint = "৩০-৫০ সেকেন্ডের Shorts স্ক্রিপ্ট" if format_type == "shorts" else "৩-৫ মিনিটের বিস্তারিত Long ভিডিও স্ক্রিপ্ট"
    prompt = (
        f"তুমি War Studio YouTube চ্যানেলের বাংলা কনটেন্ট ডিরেক্টর। "
        f"বিষয়: {topic}। ফরম্যাট: {format_type} ({length_hint})। "
        f"শুরুতে শক্তিশালী বাংলা হুক, স্পষ্ট কথ্য বাংলা স্ক্রিপ্ট, SEO ট্যাগ এবং ভিজ্যুয়াল প্রম্পট দাও।"
    )

    data = generate_gemini_json(prompt=prompt, schema=schema, model="gemini-2.5-flash")
    return VideoPlan(
        format_type=format_type,
        title_bn=str(data["title_bn"])[:100],
        description_bn=str(data["description_bn"]),
        tags=[str(t) for t in data.get("tags", [])][:15],
        script_bn=str(data["script_bn"]),
        visual_prompt=str(data["visual_prompt"]),
    )


def upload_video_rest(video_path: str, plan, token_path: str = "token.json", category_id: str = "22") -> str:
    path = Path(video_path)
    file_size = path.stat().st_size
    access_token = get_access_token(token_path)

    status = {"selfDeclaredMadeForKids": False}
    if getattr(plan, "publish_at_iso", None):
        status["privacyStatus"] = "private"
        status["publishAt"] = plan.publish_at_iso
    else:
        status["privacyStatus"] = "public"

    metadata = {
        "snippet": {
            "title": plan.title_bn[:100],
            "description": plan.description_bn,
            "tags": plan.tags[:15],
            "categoryId": category_id,
            "defaultLanguage": "bn",
            "defaultAudioLanguage": "bn",
        },
        "status": status,
    }

    init_url = "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status"
    init_req = urllib.request.Request(
        init_url,
        data=json.dumps(metadata).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json; charset=UTF-8",
            "X-Upload-Content-Length": str(file_size),
            "X-Upload-Content-Type": "video/mp4",
        },
        method="POST",
    )

    with urllib.request.urlopen(init_req, timeout=60) as resp:
        upload_url = resp.headers.get("Location")
    if not upload_url:
        raise RuntimeError("YouTube resumable upload URL পাওয়া যায়নি।")

    # Chunked upload (2MB chunks for mobile memory safety)
    chunk_size = 2 * 1024 * 1024
    video_id = None
    with open(path, "rb") as f:
        offset = 0
        while offset < file_size:
            chunk = f.read(chunk_size)
            end = offset + len(chunk) - 1
            headers = {
                "Authorization": f"Bearer {access_token}",
                "Content-Length": str(len(chunk)),
                "Content-Range": f"bytes {offset}-{end}/{file_size}",
                "Content-Type": "video/mp4",
            }
            req = urllib.request.Request(upload_url, data=chunk, headers=headers, method="PUT")
            try:
                with urllib.request.urlopen(req, timeout=180) as resp:
                    if resp.status in (200, 201):
                        video_id = json.loads(resp.read().decode("utf-8"))["id"]
            except urllib.error.HTTPError as e:
                if e.code == 308:
                    offset += len(chunk)
                    continue
                raise
            offset += len(chunk)

    if not video_id:
        raise RuntimeError("ভিডিও আপলোড শেষ হলেও video_id ফেরত আসেনি।")
    return video_id
