import importlib.util
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "visuals.py"
SPEC = importlib.util.spec_from_file_location("visuals", SCRIPT)
visuals = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(visuals)

FFMPEG = shutil.which("ffmpeg")


class StyleTests(unittest.TestCase):
    def test_known_categories_have_distinct_styles(self):
        horror = visuals.style_for("horror")
        kids = visuals.style_for("kids_sheru")
        self.assertNotEqual(horror["base"], kids["base"])
        self.assertNotEqual(horror["blobs"], kids["blobs"])

    def test_unknown_category_falls_back_to_horror(self):
        self.assertIs(visuals.style_for("nope"), visuals.DEFAULT_STYLE)
        self.assertIs(visuals.style_for(""), visuals.DEFAULT_STYLE)
        self.assertIs(visuals.style_for(None), visuals.DEFAULT_STYLE)

    def test_stock_query_is_category_aware(self):
        self.assertIn("horror", visuals.stock_query_for("horror").lower())
        self.assertIn("kids", visuals.stock_query_for("kids_sheru").lower())
        self.assertNotIn("horror", visuals.stock_query_for("kids_sheru").lower())

    def test_ai_prompt_is_category_aware(self):
        self.assertIn("horror", visuals.ai_prompt_for("horror").lower())
        self.assertIn("cartoon", visuals.ai_prompt_for("kids_sheru").lower())

    def test_filter_chain_uses_lowercase_timestamp(self):
        chain = visuals.build_filter_chain(visuals.style_for("kids_sheru"))
        self.assertIn("drawbox", chain)
        self.assertIn("sin(t*", chain)
        self.assertNotIn("sin(T*", chain)
        self.assertTrue(chain.endswith("format=yuv420p"))


@unittest.skipUnless(FFMPEG, "ffmpeg not installed")
class RenderTests(unittest.TestCase):
    def _luma(self, path):
        out = subprocess.run(
            [FFMPEG, "-hide_banner", "-i", str(path), "-vf",
             "signalstats,metadata=print:key=lavfi.signalstats.YAVG", "-f", "null", "-"],
            capture_output=True, text=True, timeout=180,
        ).stderr
        values = [float(line.split("=")[1]) for line in out.splitlines() if "YAVG" in line]
        return sum(values) / len(values) if values else None

    def test_background_is_visible_for_every_category(self):
        with tempfile.TemporaryDirectory() as tmp:
            for category in ("horror", "kids_sheru"):
                path = Path(tmp) / f"{category}.mp4"
                visuals.generate_background(category, 2.0, path)
                self.assertTrue(path.exists())
                self.assertGreater(path.stat().st_size, 10_000)
                luma = self._luma(path)
                self.assertIsNotNone(luma)
                # Never a black frame: horror is moody but still clearly lit.
                self.assertGreater(luma, 8.0, f"{category} rendered too dark ({luma})")

    def test_unknown_category_still_renders(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "unknown.mp4"
            visuals.generate_background("does-not-exist", 2.0, path)
            self.assertTrue(path.exists())
            self.assertGreater(self._luma(path), 8.0)


if __name__ == "__main__":
    unittest.main()
