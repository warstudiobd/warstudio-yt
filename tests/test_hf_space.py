"""Tests for the Hugging Face Blender renderer (hf_space/).

The security property matters most here: ``scene`` arrives from an untrusted
HTTP caller, and it must never reach Blender as code. These tests pin that, plus
the request validation and the container configuration.
"""

import ast
import importlib.util
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HF = ROOT / "hf_space"

try:
    from fastapi.testclient import TestClient
except ImportError:  # pragma: no cover
    TestClient = None

try:
    import yaml
except ImportError:  # pragma: no cover
    yaml = None


def load_app():
    spec = importlib.util.spec_from_file_location("hf_app", HF / "app.py")
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


APP = load_app()


class SceneScriptTests(unittest.TestCase):
    """The bpy script must be inert with respect to caller input."""

    @classmethod
    def setUpClass(cls):
        cls.script = APP.SCENE_SCRIPT

    def test_embedded_script_is_valid_python(self):
        ast.parse(self.script)

    def test_every_preset_has_a_builder(self):
        for name in APP.SCENE_PRESETS:
            with self.subTest(preset=name):
                self.assertIn(f"def build_{name}(", self.script)
                self.assertIn(f'"{name}": build_{name}', self.script)

    def test_parameters_come_from_environment_not_interpolation(self):
        # If any of these were an f-string or .format(), caller text would be
        # spliced into code that Blender executes.
        for var in ("RENDER_OUT_DIR", "RENDER_ENGINE", "RENDER_FRAMES",
                    "RENDER_PRESET", "RENDER_SEED"):
            self.assertIn(f'os.environ["{var}"]', self.script)

    def test_script_is_a_plain_string_literal(self):
        source = (HF / "app.py").read_text(encoding="utf-8")
        self.assertIn("SCENE_SCRIPT = r'''", source)
        # No f-prefix and no .format() call anywhere near the template.
        self.assertNotIn("SCENE_SCRIPT = f'''", source)
        self.assertNotIn("SCENE_SCRIPT.format(", source)

    def test_no_eval_or_exec_in_the_script(self):
        for dangerous in ("eval(", "exec(", "compile(", "__import__"):
            self.assertNotIn(dangerous, self.script, f"{dangerous} must not appear")

    def test_render_is_background_and_factory_startup(self):
        source = (HF / "app.py").read_text(encoding="utf-8")
        self.assertIn('"-b"', source)
        self.assertIn("--factory-startup", source)
        self.assertIn("--python-exit-code", source)

    def test_output_pattern_matches_ffmpeg_input(self):
        self.assertIn('"frame_"', self.script)
        source = (HF / "app.py").read_text(encoding="utf-8")
        self.assertIn("frame_%04d.png", source)


class RequestValidationTests(unittest.TestCase):
    def test_defaults(self):
        req = APP.RenderRequest()
        self.assertEqual(req.scene, "cube")
        self.assertEqual(req.frames, APP.DEFAULT_FRAMES)
        self.assertEqual(req.engine, "BLENDER_EEVEE_NEXT")

    def test_frames_upper_bound(self):
        with self.assertRaises(Exception):
            APP.RenderRequest(frames=APP.MAX_FRAMES + 1)

    def test_frames_lower_bound(self):
        with self.assertRaises(Exception):
            APP.RenderRequest(frames=0)

    def test_frames_at_boundaries_are_accepted(self):
        self.assertEqual(APP.RenderRequest(frames=1).frames, 1)
        self.assertEqual(APP.RenderRequest(frames=APP.MAX_FRAMES).frames, APP.MAX_FRAMES)

    def test_max_frames_is_three_hundred(self):
        self.assertEqual(APP.MAX_FRAMES, 300)

    def test_engines_are_an_allowlist(self):
        self.assertIn("BLENDER_EEVEE_NEXT", APP.ALLOWED_ENGINES)
        self.assertIn("CYCLES", APP.ALLOWED_ENGINES)
        self.assertNotIn("BLENDER_EEVEE_NEXT' OR 1=1--", APP.ALLOWED_ENGINES)


@unittest.skipUnless(TestClient, "fastapi/httpx not installed")
class EndpointTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(APP.app)

    def test_health(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_scenes_lists_presets_and_engines(self):
        response = self.client.get("/scenes")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(set(body["scenes"]), set(APP.SCENE_PRESETS))
        self.assertEqual(body["engines"], list(APP.ALLOWED_ENGINES))
        self.assertEqual(body["default_engine"], "BLENDER_EEVEE_NEXT")
        self.assertEqual(body["max_frames"], 300)

    def test_unknown_scene_is_rejected(self):
        response = self.client.post("/render", json={"scene": "rm -rf /"})
        self.assertEqual(response.status_code, 422)
        self.assertIn("Unknown scene", response.json()["detail"])

    def test_unknown_engine_is_rejected(self):
        response = self.client.post(
            "/render", json={"scene": "cube", "engine": "NOT_AN_ENGINE"}
        )
        self.assertEqual(response.status_code, 422)
        self.assertIn("Unknown engine", response.json()["detail"])

    def test_frames_over_limit_is_rejected(self):
        response = self.client.post("/render", json={"scene": "cube", "frames": 301})
        self.assertEqual(response.status_code, 422)

    def test_scene_is_normalised_to_lowercase(self):
        # Validation happens before any Blender call, so this must 422 rather
        # than reach the renderer.
        response = self.client.post("/render", json={"scene": "NOPE"})
        self.assertEqual(response.status_code, 422)


class DockerfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dockerfile = (HF / "Dockerfile").read_text(encoding="utf-8")

    def test_base_image_is_ubuntu_2204(self):
        self.assertIn("FROM ubuntu:22.04", self.dockerfile)

    def test_blender_comes_from_the_official_tarball(self):
        # apt on 22.04 ships Blender 3.x, which has no BLENDER_EEVEE_NEXT.
        self.assertIn("download.blender.org", self.dockerfile)
        self.assertNotIn("apt-get install -y blender", self.dockerfile)
        self.assertIn("blender-", self.dockerfile)

    def test_required_packages_are_installed(self):
        for package in ("python3", "python3-pip", "git", "ffmpeg", "ca-certificates"):
            self.assertIn(package, self.dockerfile)

    def test_python_dependencies_are_installed(self):
        self.assertIn("fastapi", self.dockerfile)
        self.assertIn("uvicorn", self.dockerfile)
        self.assertIn("pydantic", self.dockerfile)

    def test_runs_as_non_root_uid_1000(self):
        # HF Spaces expects uid 1000.
        self.assertIn("--uid 1000", self.dockerfile)
        self.assertIn("USER user", self.dockerfile)

    def test_listens_on_7860(self):
        self.assertIn("EXPOSE 7860", self.dockerfile)
        self.assertIn("--port", self.dockerfile)
        self.assertIn("7860", self.dockerfile)

    def test_skills_clone_is_non_fatal(self):
        # A clone failure must not break the image.
        self.assertIn("|| echo", self.dockerfile)

    def test_blender_is_smoke_tested_at_build_time(self):
        self.assertIn("blender --version", self.dockerfile)


class ReadmeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = (HF / "README.md").read_text(encoding="utf-8")

    def test_hf_front_matter(self):
        self.assertTrue(self.text.startswith("---"))
        for line in ("title: WarStudio Blender Renderer", "emoji: 🎬",
                     "sdk: docker", "app_port: 7860", "pinned: false",
                     "colorFrom: gray", "colorTo: red"):
            self.assertIn(line, self.text)

    def test_documents_the_security_decision(self):
        self.assertIn("remote code execution", self.text)
        self.assertIn("not** Python code", self.text)


@unittest.skipUnless(yaml, "pyyaml not installed")
class DeployWorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = ROOT / ".github" / "workflows" / "deploy-blender-hf.yml"
        cls.data = yaml.safe_load(path.read_text(encoding="utf-8"))
        cls.steps = cls.data["jobs"]["deploy"]["steps"]

    def _triggers(self):
        return self.data["on"] if "on" in self.data else self.data[True]

    def test_triggers_on_dispatch_and_main_push(self):
        triggers = self._triggers()
        self.assertIn("workflow_dispatch", triggers)
        self.assertEqual(triggers["push"]["branches"], ["main"])
        self.assertEqual(triggers["push"]["paths"], ["hf_space/**"])

    def test_uses_the_hf_token_secret(self):
        text = "\n".join(str(s) for s in self.steps)
        self.assertIn("secrets.HF_TOKEN", text)

    def test_sets_the_bot_identity(self):
        text = "\n".join(s.get("run", "") for s in self.steps)
        self.assertIn('user.name "warstudiobd"', text)
        self.assertIn('user.email "bot@warstudio.site"', text)

    def test_force_pushes_to_the_space(self):
        text = "\n".join(s.get("run", "") for s in self.steps)
        self.assertIn("git push --force space main", text)

    def test_pushes_contents_not_the_folder(self):
        # HF reads from the repo root; pushing hf_space/ itself would nest the
        # Dockerfile one level too deep and the build would fail.
        text = "\n".join(s.get("run", "") for s in self.steps)
        self.assertIn("cp -R hf_space/. ", text)

    def test_missing_configuration_fails_loudly(self):
        text = "\n".join(s.get("run", "") for s in self.steps)
        self.assertIn("HF_SPACE_ID repository variable is not set", text)
        self.assertIn("HF_TOKEN secret is not set", text)


if __name__ == "__main__":
    unittest.main()


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg not installed")
class EncodePipelineTests(unittest.TestCase):
    """The ffmpeg command in app.py, run for real against fake Blender frames.

    A wrong filename pattern here produces an empty mp4 with no error, so it is
    worth checking against actual ffmpeg rather than asserting on the string.
    """

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_frame_pattern_produces_a_valid_mp4(self):
        ffmpeg = shutil.which("ffmpeg")
        count = 12
        for index in range(1, count + 1):
            subprocess.run(
                [ffmpeg, "-y", "-f", "lavfi", "-i", "color=c=0x3366aa:s=320x180:d=0.1",
                 "-frames:v", "1", str(self.dir / f"frame_{index:04d}.png")],
                capture_output=True, check=True,
            )

        output = self.dir / "render.mp4"
        result = subprocess.run(
            [ffmpeg, "-y", "-framerate", str(APP.FPS), "-i", str(self.dir / "frame_%04d.png"),
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
             "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(output)],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr[-500:])
        self.assertTrue(output.exists())
        self.assertGreater(output.stat().st_size, 0)

        probe = subprocess.run([ffmpeg, "-hide_banner", "-i", str(output)],
                               capture_output=True, text=True).stderr
        self.assertIn("h264", probe)
        self.assertIn("yuv420p", probe)
        # count frames at 24 fps is exactly 0.5s
        self.assertIn("00:00:00.50", probe)

    def test_missing_frames_fail_rather_than_silently_succeed(self):
        ffmpeg = shutil.which("ffmpeg")
        output = self.dir / "render.mp4"
        result = subprocess.run(
            [ffmpeg, "-y", "-framerate", str(APP.FPS),
             "-i", str(self.dir / "frame_%04d.png"),
             "-c:v", "libx264", str(output)],
            capture_output=True, text=True,
        )
        self.assertNotEqual(result.returncode, 0)


class WaitStepTests(unittest.TestCase):
    """The post-push health check.

    Pushing to the Space only queues a build; without this step the workflow
    reports success even when the Space then fails to build, which is exactly
    how a broken deploy stays invisible.
    """

    @classmethod
    def setUpClass(cls):
        path = ROOT / ".github" / "workflows" / "deploy-blender-hf.yml"
        cls.steps = yaml.safe_load(path.read_text(encoding="utf-8"))["jobs"]["deploy"]["steps"]
        cls.wait = next((s for s in cls.steps if s.get("name", "").startswith("Wait for")), None)

    def test_the_wait_step_exists(self):
        self.assertIsNotNone(self.wait, "the post-push health check step is missing")

    def test_it_polls_the_health_endpoint(self):
        self.assertIn("/health", self.wait["run"])

    def test_it_derives_the_hf_hostname_from_the_space_id(self):
        # HF serves username/spacename at username-spacename.hf.space.
        self.assertIn('${HF_SPACE_ID%%/*}', self.wait["run"])
        self.assertIn('${HF_SPACE_ID#*/}', self.wait["run"])

    def test_a_timeout_warns_rather_than_fails(self):
        # The push already succeeded; the Space may still be building.
        self.assertIn("::warning title=HF Space::", self.wait["run"])
        self.assertNotIn("::error title=HF Space::", self.wait["run"])

    def test_it_links_the_build_log(self):
        self.assertIn("/logs", self.wait["run"])

    def test_it_polls_long_enough_for_the_blender_download(self):
        # 20 minutes: the first build fetches a several-hundred-MB tarball.
        self.assertIn("1200", self.wait["run"])

    def test_the_wait_step_comes_after_the_push(self):
        names = [s.get("name", "") for s in self.steps]
        self.assertLess(names.index("Push to Hugging Face Space"), names.index(self.wait["name"]))
