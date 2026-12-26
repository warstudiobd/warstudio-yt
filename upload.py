import argparse
import os
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
BASE_DIR = os.path.expanduser("~/warstudio_yt")
TOKEN_PATH = os.path.join(BASE_DIR, "token.json")


def get_youtube_service():
    if not os.path.exists(TOKEN_PATH):
        raise RuntimeError(
            f"token.json পাওয়া যায়নি: {TOKEN_PATH}\n"
            "auth.py চালিয়ে token.json তৈরি করুন, তারপর পুরো ফাইলের কন্টেন্ট "
            "GitHub secret YT_TOKEN_JSON-এ পেস্ট করুন।\n"
            "যাচাই: python check_credentials.py --token token.json"
        )
    try:
        creds = Credentials.from_authorized_user_file(TOKEN_PATH, SCOPES)
    except ValueError as exc:
        raise RuntimeError(
            f"token.json এর ফরম্যাট ঠিক নয়: {exc}\n"
            "প্রয়োজনীয় ক্ষেত্র: refresh_token, client_id, client_secret — অর্থাৎ "
            "auth.py থেকে তৈরি পুরো token.json, client_secret.json নয়।\n"
            "যাচাই: python check_credentials.py --token token.json"
        ) from exc
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
        with open(TOKEN_PATH, "w") as token:
            token.write(creds.to_json())
    return build("youtube", "v3", credentials=creds)



import json as _json
def _queue_pending_upload(args_list):
    q = Path("out/pending_uploads.jsonl")
    q.parent.mkdir(parents=True, exist_ok=True)
    with q.open("a", encoding="utf-8") as f:
        f.write(_json.dumps({"args": args_list}, ensure_ascii=False) + "\n")

def main():
    parser = argparse.ArgumentParser(description="Upload a video to YouTube via Termux.")
    parser.add_argument("file_path", help="Path to video file")
    parser.add_argument("title", help="Video title")
    parser.add_argument("privacy", nargs="?", default="unlisted", choices=["private", "unlisted", "public"])
    parser.add_argument("--description", default="", help="Video description")
    parser.add_argument("--tags", default="", help="Comma-separated tags")
    parser.add_argument("--category", default="22", help="YouTube categoryId (default: 22 People & Blogs)")
    parser.add_argument("--thumbnail", default="", help="Optional thumbnail image path")
    args = parser.parse_args()

    youtube = get_youtube_service()
    tags = [t.strip() for t in args.tags.split(",") if t.strip()] if args.tags else []

    body = {
        "snippet": {
            "title": args.title,
            "description": args.description,
            "tags": tags,
            "categoryId": args.category,
        },
        "status": {
            "privacyStatus": args.privacy,
        },
    }

    media = MediaFileUpload(args.file_path, resumable=True)
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)

    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            print(f"Uploading... {int(status.progress() * 100)}%")

    video_id = response["id"]
    print("Upload complete! Video ID:", video_id)
    print("URL:", f"https://youtu.be/{video_id}")

    if args.thumbnail:
        youtube.thumbnails().set(
            videoId=video_id,
            media_body=MediaFileUpload(args.thumbnail),
        ).execute()
        print("Thumbnail set.")


if __name__ == "__main__":
    main()
