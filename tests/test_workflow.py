"""Guards on .github/workflows/render.yml.

The workflow is the only thing that actually runs in production, and it has been
broken twice by edits that parsed fine as text but not as a workflow. These
tests check the parts that silently cost data or time if they regress.
"""

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "render.yml"

try:
    import yaml
except ImportError:  # pragma: no cover
    yaml = None


def load_workflow() -> dict:
    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))


def steps() -> list[dict]:
    return load_workflow()["jobs"]["build-and-deploy"]["steps"]


def step_named(name: str) -> dict:
    for step in steps():
        if step.get("name") == name:
            return step
    raise AssertionError(f"no step named {name!r}")


@unittest.skipUnless(yaml, "pyyaml not installed")
class WorkflowTests(unittest.TestCase):
    def test_workflow_parses(self):
        data = load_workflow()
        self.assertIn("build-and-deploy", data["jobs"])

    def test_artifact_retention_is_long_enough_to_download(self):
        # Uploads are blocked on missing secrets, so the artifact is the only
        # delivery path. A 1-day window destroyed episodes before they could be
        # downloaded. GitHub caps this at 400.
        retention = int(step_named("Upload rendered media")["with"]["retention-days"])
        self.assertGreaterEqual(retention, 30, "too short to rely on for manual upload")
        self.assertLessEqual(retention, 400, "GitHub's maximum")

    def test_bundle_files_are_staged(self):
        run = step_named("Stage rendered media")["run"]
        for pattern in ("thumb_", "title_", "description_", "hashtags_", "report_"):
            self.assertIn(pattern, run, f"{pattern}* is not copied into artifacts/")

    def test_upload_report_step_never_fails_the_job(self):
        # It only summarises; a broken summary must not mark the run failed.
        self.assertTrue(step_named("Upload report summary").get("if") == "always()")

    def test_report_summary_uses_a_heredoc(self):
        # Inline python -c broke on indentation and failed the whole job.
        run = step_named("Upload report summary")["run"]
        self.assertIn("<<'PY'", run)
        self.assertNotIn("python -c", run)

    def test_ffmpeg_and_bengali_font_are_installed(self):
        run = step_named("Install System Dependencies")["run"]
        self.assertIn("ffmpeg", run)
        self.assertIn("fonts-noto-core", run)

    def test_thumbnail_dependencies_are_declared(self):
        req = (ROOT / "requirements.txt").read_text(encoding="utf-8")
        for pkg in ("Pillow", "uharfbuzz", "freetype-py"):
            self.assertIn(pkg, req, f"{pkg} is imported by thumbnail.py but not installed")

    def test_category_choices_match_prompt_files(self):
        data = load_workflow()
        # YAML 1.1 reads the bare key `on:` as the boolean True.
        triggers = data["on"] if "on" in data else data[True]
        options = triggers["workflow_dispatch"]["inputs"]["category"]["options"]
        for category in options:
            shorts = ROOT / "prompts" / f"{category}_shorts.json"
            plain = ROOT / "prompts" / f"{category}.json"
            self.assertTrue(
                shorts.is_file() or plain.is_file(),
                f"category {category!r} has no prompt config",
            )


if __name__ == "__main__":
    unittest.main()
