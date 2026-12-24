from pathlib import Path
import json

BASE = Path(__file__).resolve().parent
FALLBACK_DIR = BASE / "fallbacks"
CHAIN = [
    "agnes-video-generator",
    "AI-Content-Studio",
    "vimax-agnes",
    "free-short-video-studio",
]

def available_fallbacks():
    found = []
    for name in CHAIN:
        p = FALLBACK_DIR / name
        if p.exists():
            found.append({"name": name, "path": str(p)})
    return found

def resolve_fallback_plan(topic: str, out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    plan = {
        "topic": topic,
        "chain": available_fallbacks(),
        "status": "ready",
    }
    (out_dir / "fallback_plan.json").write_text(
        json.dumps(plan, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return plan

if __name__ == "__main__":
    print(json.dumps(available_fallbacks(), ensure_ascii=False, indent=2))
