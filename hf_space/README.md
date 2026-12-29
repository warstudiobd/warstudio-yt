---
title: WarStudio Blender Renderer
emoji: 🎬
colorFrom: gray
colorTo: red
sdk: docker
app_port: 7860
pinned: false
---

# WarStudio Blender Renderer

Headless Blender 4.x behind a small HTTP API. Send a scene name and a frame
count, get back an H.264 `.mp4`.

```bash
curl -s http://localhost:7860/health
# {"status":"ok"}

curl -s -X POST http://localhost:7860/render \
  -H 'content-type: application/json' \
  -d '{"scene":"terrain","frames":120,"engine":"BLENDER_EEVEE_NEXT"}' \
  -o render.mp4
```

## Endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/health` | Liveness probe — `{"status":"ok"}` |
| `GET` | `/scenes` | Available scene presets and engines |
| `POST` | `/render` | Render a scene to mp4 |

### `POST /render` body

| Field | Type | Default | Notes |
| --- | --- | --- | --- |
| `scene` | string | `"cube"` | A preset name, **not** Python code |
| `frames` | int | `60` | 1–300 |
| `engine` | string | `"BLENDER_EEVEE_NEXT"` | `BLENDER_EEVEE_NEXT`, `BLENDER_EEVEE`, `CYCLES`, `BLENDER_WORKBENCH` |

## Why `scene` is a preset name and not code

Accepting an arbitrary Python string would be remote code execution — anyone
who can reach the Space could run anything in the container. The presets below
are the supported surface; each one is a hand-written `bpy` scene builder.

| Preset | What it renders |
| --- | --- |
| `cube` | Beveled cube, slow rotation, key light sweep |
| `terrain` | Displaced grid with a camera flyover |
| `particles` | Instanced spheres drifting on noise |
| `abstract` | Torus knot with a rotating studio rig |

## Notes

- Renders are serialised behind a lock. Blender is memory-hungry and the free
  tier has no headroom for parallel jobs, so a second request waits rather than
  getting OOM-killed.
- `CYCLES` works but is slow without a GPU. `BLENDER_EEVEE_NEXT` is the default
  for a reason.
- Very long renders can outlive HF's request timeout. Keep `frames` modest for
  interactive use.
