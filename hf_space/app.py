"""WarStudio Blender Renderer — headless Blender 4.x behind a small HTTP API.

POST /render builds a scene from a named preset, renders PNG frames with
``blender -b``, encodes them to H.264 with ffmpeg and streams the mp4 back.

The ``scene`` field is a preset *name*, never code. Interpolating caller text
into a Python file that Blender then executes would be remote code execution —
the presets below are the supported surface instead.
"""

from __future__ import annotations

import asyncio
import os
import random
import shutil
import subprocess
import tempfile
from pathlib import Path

from fastapi import BackgroundTasks, FastAPI, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from starlette.background import BackgroundTask

BLENDER_BIN = os.getenv("BLENDER_BIN", "blender")
FFMPEG_BIN = os.getenv("FFMPEG_BIN", "ffmpeg")

WIDTH = int(os.getenv("RENDER_WIDTH", "1280"))
HEIGHT = int(os.getenv("RENDER_HEIGHT", "720"))
FPS = int(os.getenv("RENDER_FPS", "24"))
MAX_FRAMES = 300
DEFAULT_FRAMES = 60
RENDER_TIMEOUT = float(os.getenv("RENDER_TIMEOUT_SEC", "1800"))

# Engine identifiers are validated against this set rather than passed through:
# an unknown value makes Blender exit non-zero with an opaque message, and a
# free-text field here has no other legitimate use.
ALLOWED_ENGINES = (
    "BLENDER_EEVEE_NEXT",
    "BLENDER_EEVEE",
    "CYCLES",
    "BLENDER_WORKBENCH",
)
DEFAULT_ENGINE = "BLENDER_EEVEE_NEXT"

SCENE_PRESETS = {
    "cube": "Beveled cube, slow rotation, sweeping key light",
    "terrain": "Noise-displaced grid with a camera flyover",
    "particles": "Instanced spheres drifting on a sine field",
    "abstract": "Torus knot with a rotating studio rig",
}

app = FastAPI(
    title="WarStudio Blender Renderer",
    description="Headless Blender 4.x scene rendering to mp4.",
    version="1.0.0",
)

# Blender is memory-hungry and the free tier has no headroom for parallel jobs.
# A second request waits instead of getting OOM-killed mid-render.
_render_lock = asyncio.Lock()


class RenderRequest(BaseModel):
    """Body for POST /render."""

    scene: str = Field(default="cube", description="Preset name, not Python code")
    frames: int = Field(default=DEFAULT_FRAMES, ge=1, le=MAX_FRAMES)
    engine: str = Field(default=DEFAULT_ENGINE, description="Blender render engine")


class RenderError(RuntimeError):
    """Raised when Blender or ffmpeg fails; carries the useful log tail."""


# ── The bpy scene script ───────────────────────────────────────────────────
# Runs inside Blender's own bundled Python, not the system interpreter that
# hosts FastAPI. Parameters arrive through the environment rather than being
# interpolated into the source, so nothing caller-supplied is ever executed.
SCENE_SCRIPT = r'''
import math
import os
import random

import bpy
from mathutils import Vector
from mathutils import noise as bnoise

OUT_DIR = os.environ["RENDER_OUT_DIR"]
ENGINE = os.environ["RENDER_ENGINE"]
FRAMES = int(os.environ["RENDER_FRAMES"])
PRESET = os.environ["RENDER_PRESET"]
SEED = int(os.environ["RENDER_SEED"])

WIDTH, HEIGHT, FPS = 1280, 720, 24
random.seed(SEED)


def reset_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for collection in (bpy.data.meshes, bpy.data.curves, bpy.data.materials,
                       bpy.data.lights, bpy.data.cameras):
        for block in list(collection):
            if block.users == 0:
                collection.remove(block)


def configure_render():
    scene = bpy.context.scene
    scene.render.engine = ENGINE
    scene.render.resolution_x = WIDTH
    scene.render.resolution_y = HEIGHT
    scene.render.resolution_percentage = 100
    scene.render.fps = FPS
    scene.frame_start = 1
    scene.frame_end = FRAMES
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = os.path.join(OUT_DIR, "frame_")

    if ENGINE.startswith("BLENDER_EEVEE"):
        eevee = getattr(scene, "eevee", None)
        if eevee is not None:
            if hasattr(eevee, "taa_render_samples"):
                eevee.taa_render_samples = 32
            if hasattr(eevee, "use_raytracing"):
                eevee.use_raytracing = True
    elif ENGINE == "CYCLES":
        scene.cycles.samples = 32
        scene.cycles.device = "CPU"
    return scene


def make_world(scene, colour=(0.02, 0.03, 0.06), strength=0.5):
    world = bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    background = world.node_tree.nodes.get("Background")
    if background:
        background.inputs["Color"].default_value = (*colour, 1.0)
        background.inputs["Strength"].default_value = strength


def set_input(bsdf, names, value):
    """Set the first matching Principled BSDF input.

    Blender renamed several inputs in 4.0 (Emission -> Emission Color, and so
    on), so the same script has to work across versions.
    """
    for name in names:
        if name in bsdf.inputs:
            bsdf.inputs[name].default_value = value
            return True
    return False


def make_material(name, base, roughness=0.4, metallic=0.0,
                  emission=None, strength=0.0):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    bsdf = material.node_tree.nodes.get("Principled BSDF")
    if bsdf is None:
        return material
    bsdf.inputs["Base Color"].default_value = (*base, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if emission is not None:
        set_input(bsdf, ("Emission Color", "Emission"), (*emission, 1.0))
        set_input(bsdf, ("Emission Strength",), strength)
    return material


def add_camera(scene, location, target=(0.0, 0.0, 0.0), lens=50.0):
    data = bpy.data.cameras.new("Camera")
    camera = bpy.data.objects.new("Camera", data)
    bpy.context.collection.objects.link(camera)
    camera.location = location
    data.lens = lens
    direction = Vector(target) - camera.location
    camera.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    scene.camera = camera
    return camera


def add_light(location, energy=800.0, colour=(1.0, 0.95, 0.85), size=4.0):
    data = bpy.data.lights.new("Light", type="AREA")
    data.energy = energy
    data.color = colour
    data.shape = "DISK"
    data.size = size
    light = bpy.data.objects.new("Light", data)
    bpy.context.collection.objects.link(light)
    light.location = location
    direction = Vector((0.0, 0.0, 0.0)) - light.location
    light.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    return light


def linear_interpolation(obj):
    """Constant-speed animation; Bezier easing makes rotation stutter."""
    try:
        action = obj.animation_data.action if obj.animation_data else None
        if action is None:
            return
        for fcurve in action.fcurves:
            for point in fcurve.keyframe_points:
                point.interpolation = "LINEAR"
    except Exception:
        # Blender 4.4+ moved fcurves behind slotted actions; keyframes still
        # play correctly, only the interpolation hint is skipped.
        pass


def spin(obj, axis="Z", turns=1.0):
    obj.rotation_mode = "XYZ"
    start = list(obj.rotation_euler)
    end = list(start)
    end["XYZ".index(axis)] += math.tau * turns
    for frame, angles in ((1, start), (FRAMES, end)):
        obj.rotation_euler = angles
        obj.keyframe_insert(data_path="rotation_euler", frame=frame)
    linear_interpolation(obj)


def build_cube():
    bpy.ops.mesh.primitive_cube_add(size=2.0, location=(0.0, 0.0, 0.0))
    cube = bpy.context.active_object
    bevel = cube.modifiers.new("Bevel", "BEVEL")
    bevel.width = 0.12
    bevel.segments = 3
    cube.data.materials.append(
        make_material("Cube", (0.85, 0.30, 0.20), roughness=0.25, metallic=0.35)
    )
    spin(cube, "Z", 1.0)
    spin(cube, "Y", 0.5)

    bpy.ops.mesh.primitive_plane_add(size=30.0, location=(0.0, 0.0, -1.4))
    floor = bpy.context.active_object
    floor.data.materials.append(
        make_material("Floor", (0.12, 0.13, 0.17), roughness=0.8)
    )

    key = add_light((5.0, -5.0, 7.0), energy=1400.0)
    key.rotation_mode = "XYZ"
    for frame, angle in ((1, -0.8), (FRAMES, 0.8)):
        key.rotation_euler = (0.6, 0.0, angle)
        key.keyframe_insert(data_path="rotation_euler", frame=frame)
    linear_interpolation(key)
    add_light((-6.0, 4.0, 3.0), energy=500.0, colour=(0.45, 0.60, 1.0), size=6.0)
    add_camera(bpy.context.scene, (5.2, -6.0, 3.4), (0.0, 0.0, 0.0), lens=52.0)
    make_world(bpy.context.scene, (0.02, 0.025, 0.05), 0.4)


def build_terrain():
    bpy.ops.mesh.primitive_grid_add(
        x_subdivisions=80, y_subdivisions=80, size=12.0, location=(0.0, 0.0, 0.0)
    )
    grid = bpy.context.active_object
    mesh = grid.data
    for vertex in mesh.vertices:
        height = bnoise.noise(Vector((vertex.co.x * 0.45, vertex.co.y * 0.45, SEED * 0.01)))
        vertex.co.z = height * 1.6
    mesh.update()

    subsurf = grid.modifiers.new("Smooth", "SUBSURF")
    subsurf.levels = 1
    subsurf.render_levels = 1
    grid.data.materials.append(
        make_material("Terrain", (0.16, 0.34, 0.20), roughness=0.95)
    )

    camera = add_camera(bpy.context.scene, (0.0, -14.0, 5.0), (0.0, 0.0, 0.5), lens=35.0)
    camera.rotation_mode = "XYZ"
    for frame, location in (
        (1, (-9.0, -11.0, 4.2)),
        (FRAMES // 2, (7.0, -10.0, 6.0)),
        (FRAMES, (-4.0, 12.0, 4.6)),
    ):
        camera.location = location
        camera.keyframe_insert(data_path="location", frame=frame)
        direction = Vector((0.0, 0.0, 0.4)) - camera.location
        camera.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        camera.keyframe_insert(data_path="rotation_euler", frame=frame)
    linear_interpolation(camera)

    add_light((10.0, -8.0, 12.0), energy=2200.0, colour=(1.0, 0.88, 0.70), size=8.0)
    make_world(bpy.context.scene, (0.05, 0.07, 0.12), 0.8)


def build_particles():
    count = 140
    palette = ((0.95, 0.35, 0.45), (0.35, 0.70, 0.95), (0.55, 0.90, 0.55))
    sphere = bpy.data.meshes.new("SphereMesh")
    bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=0.16)
    template = bpy.context.active_object
    template_mesh = template.data
    bpy.data.objects.remove(template)

    for index in range(count):
        obj = bpy.data.objects.new(f"Particle{index}", template_mesh)
        bpy.context.collection.objects.link(obj)
        obj.location = (
            random.uniform(-6.0, 6.0),
            random.uniform(-6.0, 6.0),
            random.uniform(-3.0, 4.0),
        )
        obj.scale = (1.0,) * 3
        obj.data.materials.append(
            make_material(
                f"Mat{index % 3}",
                palette[index % 3],
                roughness=0.2,
                emission=palette[index % 3],
                strength=0.6,
            )
        )
        phase = random.uniform(0.0, math.tau)
        amplitude = random.uniform(0.6, 2.0)
        speed = random.uniform(0.5, 1.5)
        for frame in (1, FRAMES):
            obj.location.z += amplitude * math.sin(phase + speed * frame * 0.05)
            obj.keyframe_insert(data_path="location", frame=frame)
        linear_interpolation(obj)

    add_camera(bpy.context.scene, (0.0, -13.0, 3.0), (0.0, 0.0, 0.5), lens=45.0)
    add_light((6.0, -6.0, 8.0), energy=1200.0, size=6.0)
    make_world(bpy.context.scene, (0.015, 0.02, 0.045), 0.3)


def build_abstract():
    bpy.ops.mesh.primitive_torus_add(
        major_segments=96,
        minor_segments=24,
        major_radius=2.2,
        minor_radius=0.55,
        location=(0.0, 0.0, 0.0),
    )
    torus = bpy.context.active_object
    torus.data.materials.append(
        make_material("Torus", (0.20, 0.55, 0.95), roughness=0.15, metallic=0.85)
    )
    spin(torus, "X", 1.0)
    spin(torus, "Z", 0.5)

    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=0.9, location=(0.0, 0.0, 0.0))
    core = bpy.context.active_object
    core.data.materials.append(
        make_material("Core", (1.0, 0.55, 0.15), roughness=0.3,
                      emission=(1.0, 0.45, 0.10), strength=2.5)
    )
    core.rotation_mode = "XYZ"
    for frame, scale in ((1, (0.8, 0.8, 0.8)), (FRAMES, (1.3, 1.3, 1.3))):
        core.scale = scale
        core.keyframe_insert(data_path="scale", frame=frame)
    linear_interpolation(core)

    camera = add_camera(bpy.context.scene, (5.5, -5.5, 2.6), (0.0, 0.0, 0.0), lens=50.0)
    camera.rotation_mode = "XYZ"
    for frame, location in (
        (1, (5.5, -5.5, 2.6)),
        (FRAMES // 2, (-5.5, -4.0, 3.2)),
        (FRAMES, (4.0, 6.0, 2.2)),
    ):
        camera.location = location
        camera.keyframe_insert(data_path="location", frame=frame)
        direction = Vector((0.0, 0.0, 0.0)) - camera.location
        camera.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        camera.keyframe_insert(data_path="rotation_euler", frame=frame)
    linear_interpolation(camera)

    add_light((5.0, -5.0, 6.0), energy=1500.0, colour=(1.0, 0.9, 0.8), size=5.0)
    add_light((-6.0, 3.0, 2.0), energy=900.0, colour=(0.4, 0.55, 1.0), size=7.0)
    make_world(bpy.context.scene, (0.02, 0.025, 0.05), 0.35)


BUILDERS = {
    "cube": build_cube,
    "terrain": build_terrain,
    "particles": build_particles,
    "abstract": build_abstract,
}

reset_scene()
scene = configure_render()
BUILDERS[PRESET]()
bpy.ops.render.render(animation=True)
print(f"RENDER_COMPLETE frames={FRAMES} preset={PRESET} engine={ENGINE}")
'''


def _log_tail(text: str, limit: int = 1200) -> str:
    """The end of a Blender log, which is where the actual error is."""
    text = (text or "").strip()
    return text[-limit:] if len(text) > limit else text


def _run_blender(workdir: Path, request: RenderRequest) -> None:
    scene_py = workdir / "scene.py"
    scene_py.write_text(SCENE_SCRIPT, encoding="utf-8")

    env = dict(os.environ)
    env.update({
        "RENDER_OUT_DIR": str(workdir),
        "RENDER_ENGINE": request.engine,
        "RENDER_FRAMES": str(request.frames),
        "RENDER_PRESET": request.scene,
        "RENDER_SEED": str(random.randrange(1_000_000)),
    })

    try:
        result = subprocess.run(
            [
                BLENDER_BIN,
                "-b",                       # background, no GUI
                "--factory-startup",        # ignore user prefs and add-ons
                "--python-exit-code", "1",  # a script error must not look like success
                "--python", str(scene_py),
            ],
            env=env,
            capture_output=True,
            text=True,
            timeout=RENDER_TIMEOUT,
        )
    except FileNotFoundError as exc:
        raise RenderError(f"Blender binary not found: {BLENDER_BIN}") from exc
    except subprocess.TimeoutExpired as exc:
        raise RenderError(f"Blender exceeded the {RENDER_TIMEOUT:g}s limit") from exc

    if result.returncode != 0:
        raise RenderError(
            f"Blender exited {result.returncode}:\n{_log_tail(result.stderr or result.stdout)}"
        )

    rendered = sorted(workdir.glob("frame_*.png"))
    if not rendered:
        raise RenderError(
            f"Blender reported success but wrote no frames:\n{_log_tail(result.stdout)}"
        )


def _encode_mp4(workdir: Path) -> Path:
    output = workdir / "render.mp4"
    try:
        result = subprocess.run(
            [
                FFMPEG_BIN, "-y",
                "-framerate", str(FPS),
                "-i", str(workdir / "frame_%04d.png"),
                "-c:v", "libx264",
                "-preset", "veryfast",
                "-crf", "23",
                "-pix_fmt", "yuv420p",
                "-movflags", "+faststart",
                str(output),
            ],
            capture_output=True,
            text=True,
            timeout=RENDER_TIMEOUT,
        )
    except FileNotFoundError as exc:
        raise RenderError(f"ffmpeg binary not found: {FFMPEG_BIN}") from exc

    if result.returncode != 0 or not output.exists():
        raise RenderError(f"ffmpeg failed:\n{_log_tail(result.stderr or result.stdout)}")
    return output


def _render_sync(request: RenderRequest, workdir: Path) -> Path:
    _run_blender(workdir, request)
    return _encode_mp4(workdir)


@app.get("/health")
async def health() -> dict:
    """Liveness probe for HF Spaces."""
    return {"status": "ok"}


@app.get("/scenes")
async def scenes() -> dict:
    """What can be rendered, so a caller does not have to guess."""
    return {
        "scenes": SCENE_PRESETS,
        "engines": list(ALLOWED_ENGINES),
        "default_engine": DEFAULT_ENGINE,
        "max_frames": MAX_FRAMES,
        "resolution": f"{WIDTH}x{HEIGHT}",
        "fps": FPS,
    }


@app.post("/render")
async def render(request: RenderRequest) -> FileResponse:
    """Render a preset to mp4 and return it.

    Renders are serialised. The temp directory is removed once the response has
    been sent, so a failed or abandoned request does not leak disk.
    """
    scene_name = request.scene.strip().lower()
    if scene_name not in SCENE_PRESETS:
        raise HTTPException(
            status_code=422,
            detail=f"Unknown scene {request.scene!r}. Available: {sorted(SCENE_PRESETS)}",
        )
    if request.engine not in ALLOWED_ENGINES:
        raise HTTPException(
            status_code=422,
            detail=f"Unknown engine {request.engine!r}. Available: {list(ALLOWED_ENGINES)}",
        )

    request = request.model_copy(update={"scene": scene_name})

    async with _render_lock:
        workdir = Path(tempfile.mkdtemp(prefix="warstudio_render_"))
        try:
            mp4 = await run_in_threadpool(_render_sync, request, workdir)
        except RenderError as exc:
            shutil.rmtree(workdir, ignore_errors=True)
            raise HTTPException(status_code=500, detail=str(exc)) from exc
        except Exception as exc:  # noqa: BLE001
            shutil.rmtree(workdir, ignore_errors=True)
            raise HTTPException(status_code=500, detail=f"Render failed: {exc}") from exc

        filename = f"warstudio_{scene_name}_{request.frames}f.mp4"
        return FileResponse(
            mp4,
            media_type="video/mp4",
            filename=filename,
            background=BackgroundTask(shutil.rmtree, str(workdir), ignore_errors=True),
        )
