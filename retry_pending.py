import json, subprocess, sys
from pathlib import Path

q_path = Path("out/pending_uploads.jsonl")
if not q_path.exists():
    print("No pending_uploads.jsonl found.")
    sys.exit(0)

lines = [l.strip() for l in q_path.read_text(encoding="utf-8").splitlines() if l.strip()]
remaining = []
for line in lines:
    item = json.loads(line)
    args = item.get("args", [])
    cmd = ["python", "upload.py"] + args
    print("Retrying:", " ".join(cmd))
    res = subprocess.run(cmd)
    if res.returncode != 0:
        remaining.append(line)

q_path.write_text("\n".join(remaining) + ("\n" if remaining else ""), encoding="utf-8")
print(f"Done. Remaining queued: {len(remaining)}")
