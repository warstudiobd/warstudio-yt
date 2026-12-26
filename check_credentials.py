"""Validate the upload credentials before they go into GitHub secrets.

The YouTube token is the part that goes wrong most often: ``YT_TOKEN_JSON`` must
hold the *whole* ``token.json`` that ``auth.py`` produces, not an access token
and not the ``client_secret.json`` from Google Cloud. Both look plausible when
pasted, and the failure only shows up later as

    ValueError: Authorized user info was not in the expected format, missing
    fields refresh_token, client_secret, client_id.

Run this locally first::

    python check_credentials.py --token token.json
    python check_credentials.py --fb-token "$FB_PAGE_TOKEN"
    python check_credentials.py --both

It never prints a secret value, only whether each required field is present.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Fields google.oauth2.credentials.Credentials.from_authorized_user_file needs.
REQUIRED_TOKEN_FIELDS = ("refresh_token", "client_id", "client_secret")
OPTIONAL_TOKEN_FIELDS = ("token", "token_uri", "scopes", "expiry", "id_token")

# What a Google Cloud OAuth client file looks like instead. If the user pasted
# this by mistake it has an "installed" or "web" wrapper and no token fields.
CLIENT_SECRET_WRAPPERS = ("installed", "web")


def check_token_json(raw: str) -> tuple[bool, list[str]]:
    """Validate the contents intended for ``YT_TOKEN_JSON``.

    Returns ``(ok, messages)``. Messages describe problems, never secret values.
    """
    messages: list[str] = []

    raw = (raw or "").strip()
    if not raw:
        return False, ["token.json খালি — auth.py চালিয়ে টোকেন তৈরি করুন।"]

    # A common mistake: the secret was pasted with surrounding quotes or as a
    # Python/JS literal rather than raw JSON.
    if raw[:1] in ("'", '"') and raw[-1:] == raw[:1]:
        messages.append(
            "টোকেনের ওপরে/নিচে অতিরিক্ত কোটেশন আছে — শুধু JSON অংশটি পেস্ট করুন।"
        )
        raw = raw[1:-1].strip()

    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        return False, [
            f"JSON ভাঙা: {exc.msg} (লাইন {exc.lineno}, কলাম {exc.colno})।",
            "পুরো token.json ফাইলটির কন্টেন্ট পেস্ট করুন, অন্ধকৃত করে নয়।",
        ]

    if not isinstance(data, dict):
        return False, ["টোকেন JSON অবজেক্ট নয়।"]

    # Report the keys that ARE present. Key names are not secrets, and seeing
    # them is usually enough to recognise what was pasted by mistake.
    keys = sorted(data.keys())
    messages.append("পাওয়া গেল কীগুলো: " + ", ".join(keys[:14]) + ("…" if len(keys) > 14 else ""))

    wrapper = next((k for k in CLIENT_SECRET_WRAPPERS if k in data), None)
    if wrapper:
        return False, messages + [
            f"এটি token.json নয় — এটি Google Cloud-এর OAuth client ফাইল "
            f"('{wrapper}' কী আছে)।",
            "auth.py চালিয়ে যে token.json তৈরি হয় সেটি পেস্ট করতে হবে, "
            "client_secret.json নয়।",
        ]

    if data.get("type") == "service_account":
        return False, messages + [
            "এটি service account কী, token.json নয়।",
            "service account দিয়ে ব্যক্তিগত YouTube চ্যানেলে আপলোড করা যায় না — "
            "এর জন্য OAuth consent flow লাগে, অর্থাৎ auth.py চালাতে হবে।",
        ]

    if data.get("access_token") and not data.get("refresh_token"):
        return False, messages + [
            "এটি শুধু access token, token.json নয়।",
            "access token কয়েক ঘণ্টায় শেষ হয়ে যায় এবং এর সাথে "
            "refresh_token/client_id/client_secret থাকে না।",
        ]

    missing = [f for f in REQUIRED_TOKEN_FIELDS if not data.get(f)]
    if missing:
        messages.append(
            "অনুপস্থিত ক্ষেত্র: " + ", ".join(missing) + "।"
        )
        if "refresh_token" in missing:
            messages.append(
                "refresh_token সাধারণত তখনই আসে যখন OAuth ফ্লো-তে "
                "prompt='consent' ও access_type='offline' দেওয়া হয় — auth.py ইতিমধ্যে "
                "এটি করে, তাই সেটি আবার চালান।"
            )

    present_optional = [f for f in OPTIONAL_TOKEN_FIELDS if data.get(f)]
    if not data.get("token"):
        messages.append(
            "সতর্কতা: 'token' (access token) নেই — upload.py এটি নিজে refresh "
            "করতে পারে, তাই এটি ব্লকার নয়।"
        )

    ok = not missing
    if ok:
        messages.append(
            "ঠিক আছে — প্রয়োজনীয় সব ক্ষেত্র আছে ("
            + ", ".join(present_optional)
            + ")।"
        )
    return ok, messages


def check_fb_token(raw: str) -> tuple[bool, list[str]]:
    """Cheap sanity check for ``FB_PAGE_TOKEN``.

    A Page access token is a long opaque string. There is no format to parse
    here, so this only catches the obvious mistakes — empty, truncated, or
    pasted with a ``Bearer`` prefix or quotes.
    """
    raw = (raw or "").strip()
    if not raw:
        return False, [
            "FB_PAGE_TOKEN খালি — GitHub secret সেট করা হয়নি।",
            "Facebook-এর Graph API Explorer থেকে Page access token নিন, "
            "অথবা একটি long-lived Page token তৈরি করুন।",
        ]

    messages: list[str] = []
    if raw.lower().startswith("bearer "):
        raw = raw[7:].strip()
        messages.append("'Bearer ' উপসর্গটি সরিয়ে শুধু টোকেনটি পেস্ট করুন।")
    if raw[:1] in ("'", '"') and raw[-1:] == raw[:1]:
        messages.append("টোকেনের ওপরে/নিচে কোটেশন আছে — সরিয়ে ফেলুন।")
    if len(raw) < 40:
        messages.append(
            f"টোকেনটি খুব ছোট ({len(raw)} অক্ষর) — সম্ভবত কেটে গেছে।"
        )
    if messages:
        return False, messages
    return True, [f"দৈর্ঘ্য ঠিক মনে হচ্ছে ({len(raw)} অক্ষর)।"]


def _read_source(path: str | None, literal: str | None, label: str) -> str:
    if literal is not None:
        return literal
    if path:
        p = Path(path)
        if not p.is_file():
            print(f"[ERR] {label} ফাইল পাওয়া যায়নি: {path}", file=sys.stderr)
            return ""
        return p.read_text(encoding="utf-8")
    return ""


def main() -> int:
    parser = argparse.ArgumentParser(
        description="GitHub secret-এ পেস্ট করার আগে আপলোড ক্রেডেনশিয়াল যাচাই করুন।"
    )
    parser.add_argument("--token", metavar="FILE", help="token.json ফাইলের পথ")
    parser.add_argument("--token-json", metavar="TEXT", help="সরাসরি JSON টেক্সট")
    parser.add_argument("--fb-token", metavar="TEXT", help="FB_PAGE_TOKEN-এর মান")
    parser.add_argument("--fb-file", metavar="FILE", help="FB token সহ ফাইল")
    parser.add_argument("--both", action="store_true",
                        help="token.json ও fb_token.txt (রিপো রুটে) একসাথে যাচাই")
    args = parser.parse_args()

    checks: list[tuple[str, str]] = []

    if args.both:
        checks.append(("YouTube (token.json)", _read_source("token.json", None, "token.json")))
        checks.append(("Facebook (fb_token.txt)", _read_source("fb_token.txt", None, "fb_token.txt")))
    else:
        if args.token or args.token_json:
            checks.append(("YouTube (token.json)", _read_source(args.token, args.token_json, "token.json")))
        if args.fb_token is not None or args.fb_file:
            checks.append(("Facebook (FB_PAGE_TOKEN)", _read_source(args.fb_file, args.fb_token, "fb_token.txt")))

    if not checks:
        parser.print_help()
        print("\nউদাহরণ: python check_credentials.py --both", file=sys.stderr)
        return 2

    all_ok = True
    for label, raw in checks:
        if "YouTube" in label:
            ok, messages = check_token_json(raw)
        else:
            ok, messages = check_fb_token(raw)
        print(f"\n{'✅' if ok else '❌'} {label}")
        for m in messages:
            print(f"   {m}")
        all_ok = all_ok and ok

    print()
    if all_ok:
        print("সব ঠিক আছে — এই মানগুলো GitHub secret-এ পেস্ট করুন।")
        return 0
    print("উপরের সমস্যাগুলো ঠিক না করা পর্যন্ত আপলোড কাজ করবে না।")
    return 1


if __name__ == "__main__":
    sys.exit(main())
