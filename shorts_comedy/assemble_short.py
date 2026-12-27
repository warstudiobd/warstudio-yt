import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "out"
manifest = json.loads((OUT / "manifest.json").read_text(encoding="utf-8"))

seg_files = []
for item in manifest["lines"]:
    idx = item["index"]
    clip = Path(item["clip"])
    audio = Path(item["audio"])
    seg = OUT / f"seg_{idx}.mp4"

    if clip.exists() and audio.exists():
        cmd = [
            "ffmpeg", "-y",
            "-stream_loop", "-1", "-i", str(clip),
            "-i", str(audio),
            "-vf", "scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,fps=30",
            "-c:v", "libx264", "-preset", "fast", "-crf", "22",
            "-c:a", "aac", "-b:a", "128k",
            "-shortest", str(seg),
        ]
        subprocess.run(cmd, check=True)
        seg_files.append(seg)

if not seg_files:
    raise RuntimeError("No valid segments found in manifest.json")

list_txt = OUT / "concat.txt"
list_txt.write_text("\n".join(f"file '{p.name}'" for p in seg_files), encoding="utf-8")

merged = OUT / "merged_voice.mp4"
subprocess.run([
    "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(list_txt),
    "-c", "copy", str(merged),
], check=True)

final_out = OUT / "final_short.mp4"
music_path = Path(manifest.get("music", ""))
if music_path.exists():
    subprocess.run([
        "ffmpeg", "-y",
        "-i", str(merged),
        "-stream_loop", "-1", "-i", str(music_path),
        "-filter_complex", "[1:a]volume=0.18[bgm];[0:a][bgm]amix=inputs=2:duration=first[aout]",
        "-map", "0:v", "-map", "[aout]",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
        str(final_out),
    ], check=True)
else:
    final_out.write_bytes(merged.read_bytes())

print("Built:", final_out)
