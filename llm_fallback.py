import json
import os
import urllib.request

def _post_json(url: str, headers: dict, payload: dict, timeout: int = 30) -> str:
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", **headers},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    choices = data.get("choices") or []
    if not choices:
        raise RuntimeError(f"Empty choices from {url}")
    return (choices[0].get("message") or {}).get("content", "").strip()

def generate_script_fallback(prompt: str, system: str = "You are a concise horror scriptwriter.") -> str:
    groq_key = os.getenv("GROQ_API_KEY", "").strip()
    if groq_key:
        try:
            return _post_json(
                "https://api.groq.com/openai/v1/chat/completions",
                {"Authorization": f"Bearer {groq_key}"},
                {
                    "model": os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"),
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": prompt},
                    ],
                    "temperature": 0.7,
                },
            )
        except Exception as e:
            print(f"[WARN] Groq fallback failed: {e}")

    or_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if or_key:
        return _post_json(
            "https://openrouter.ai/api/v1/chat/completions",
            {
                "Authorization": f"Bearer {or_key}",
                "HTTP-Referer": "https://warstudio.site",
                "X-Title": "WarStudio YT",
            },
            {
                "model": os.getenv("OPENROUTER_MODEL", "openrouter/free"),
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": prompt},
                ],
            },
        )

    raise RuntimeError("No working LLM fallback API key (GROQ_API_KEY / OPENROUTER_API_KEY)")

if __name__ == "__main__":
    out = generate_script_fallback("Write a 2-sentence Bangla horror hook.")
    print("OK:", out[:200])
