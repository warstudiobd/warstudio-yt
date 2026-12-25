"""Regression tests for how run_daily.py resolves its category config.

``horror.json`` was never loaded: the loader only looked for
``prompts/<category>_shorts.json``, so horror silently fell back to an empty
config, ``is_longform`` returned False, and the channel rendered 45-second
videos instead of 10-20 minute ones. These tests pin the lookup.
"""

import ast
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "run_daily.py").read_text(encoding="utf-8")


def load_function(name: str):
    """Exec a single top-level function out of run_daily.py.

    run_daily.py is a script, not an importable module — importing it would run
    the whole pipeline. Pulling the function out by AST keeps the test honest
    without side effects.
    """
    tree = ast.parse(SOURCE)
    fn = next(
        (n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name),
        None,
    )
    if fn is None:
        raise AssertionError(f"{name} not found in run_daily.py")
    namespace = {"__file__": str(ROOT / "run_daily.py"), "Path": Path, "json": json}
    exec(compile(ast.Module(body=[fn], type_ignores=[]), "<run_daily>", "exec"), namespace)
    return namespace[name]


_lf_spec = importlib.util.spec_from_file_location("longform", ROOT / "longform.py")
longform = importlib.util.module_from_spec(_lf_spec)
assert _lf_spec.loader is not None
_lf_spec.loader.exec_module(longform)

_load_category_config = load_function("_load_category_config")


class CategoryConfigLookupTests(unittest.TestCase):
    def test_horror_config_is_found_without_the_shorts_suffix(self):
        cfg = _load_category_config("horror")
        self.assertTrue(cfg, "prompts/horror.json was not loaded")
        self.assertEqual(len(cfg["structure_template"]), 17)

    def test_sheru_config_still_loads(self):
        cfg = _load_category_config("kids_sheru")
        self.assertTrue(cfg, "prompts/kids_sheru_shorts.json was not loaded")
        self.assertEqual(len(cfg["structure_template"]), 7)

    def test_unknown_category_returns_empty_dict(self):
        self.assertEqual(_load_category_config("does-not-exist"), {})

    def test_every_prompt_file_is_reachable(self):
        """Each config must be loadable by the category that names it."""
        for path in sorted((ROOT / "prompts").glob("*.json")):
            with self.subTest(path=path.name):
                stem = path.stem
                category = stem[: -len("_shorts")] if stem.endswith("_shorts") else stem
                cfg = _load_category_config(category)
                self.assertTrue(cfg, f"{path.name} is not reachable as category {category!r}")

    def test_broken_json_degrades_to_empty(self):
        prompts = ROOT / "prompts"
        broken = prompts / "_test_broken.json"
        broken.write_text("{not valid json", encoding="utf-8")
        try:
            self.assertEqual(_load_category_config("_test_broken"), {})
        finally:
            broken.unlink()

    def test_non_object_json_degrades_to_empty(self):
        prompts = ROOT / "prompts"
        listed = prompts / "_test_list.json"
        listed.write_text("[1, 2, 3]", encoding="utf-8")
        try:
            self.assertEqual(_load_category_config("_test_list"), {})
        finally:
            listed.unlink()


class LongformDetectionRegressionTests(unittest.TestCase):
    """The bug was silent: no config meant no long-form path at all."""

    def test_horror_is_detected_as_longform(self):
        cfg = _load_category_config("horror")
        self.assertTrue(
            longform.is_longform(cfg),
            "horror must take the chapter-based path, not a single call",
        )

    def test_sheru_is_not_longform(self):
        cfg = _load_category_config("kids_sheru")
        self.assertFalse(longform.is_longform(cfg))

    def test_empty_config_is_not_longform(self):
        # This is what happened before the fix: an empty dict looks harmless.
        self.assertFalse(longform.is_longform({}))

    def test_horror_chapter_budget_covers_the_target_duration(self):
        cfg = _load_category_config("horror")
        chapters = longform.chapter_count(cfg)
        per_chapter = cfg["format"]["words_per_chapter"]
        # ~2.5 words/sec of Bangla narration.
        minutes = chapters * per_chapter / 2.5 / 60
        self.assertGreaterEqual(minutes, 10, "horror must reach the 10 minute floor")
        self.assertLessEqual(minutes, 25, "horror must stay near the 20 minute ceiling")


if __name__ == "__main__":
    unittest.main()
