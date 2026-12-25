import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "longform.py"
SPEC = importlib.util.spec_from_file_location("longform", SCRIPT)
longform = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(longform)


def load_prompt(name: str) -> dict:
    return json.loads((ROOT / "prompts" / name).read_text(encoding="utf-8"))


HORROR = load_prompt("horror.json")
SHERU = load_prompt("kids_sheru_shorts.json")


class LongformDetectionTests(unittest.TestCase):
    def test_horror_is_longform(self):
        self.assertTrue(longform.is_longform(HORROR))

    def test_sheru_shorts_are_not_longform(self):
        self.assertFalse(longform.is_longform(SHERU))

    def test_missing_format_is_not_longform(self):
        self.assertFalse(longform.is_longform({}))
        self.assertFalse(longform.is_longform({"format": {}}))

    def test_chapter_count_comes_from_config(self):
        self.assertEqual(longform.chapter_count(HORROR), 8)

    def test_chapter_count_is_clamped(self):
        self.assertEqual(longform.chapter_count({"format": {"chapters": 1}}), 3)
        self.assertEqual(longform.chapter_count({"format": {"chapters": 999}}), 20)
        self.assertEqual(longform.chapter_count({"format": {"chapters": "nope"}}),
                         longform.DEFAULT_CHAPTERS)


class PromptTests(unittest.TestCase):
    def test_outline_prompt_carries_structure_and_contract(self):
        p = longform.build_outline_prompt("horror", HORROR, 15, "horror")
        self.assertIn("সতর্কতা ১", p)
        self.assertIn("ভয় ৩", p)
        self.assertIn("chapters", p)
        self.assertIn("8টি অধ্যায়", p)

    def test_chapter_prompt_includes_previous_tail(self):
        chapters = [{"summary": f"সারসংক্ষেপ {i}"} for i in range(3)]
        p = longform.build_chapter_prompt(HORROR, "টাইটেল", chapters, 1, "আগের শেষ লাইন")
        self.assertIn("সারসংক্ষেপ 1", p)
        self.assertIn("আগের শেষ লাইন", p)
        self.assertIn("অধ্যায় 2/3", p)

    def test_first_chapter_has_no_previous_tail(self):
        chapters = [{"summary": "শুরু"}]
        p = longform.build_chapter_prompt(HORROR, "টাইটেল", chapters, 0)
        self.assertNotIn("আগের অধ্যায়ের শেষাংশ", p)

    def test_chapter_prompt_bounds_the_word_count(self):
        chapters = [{"summary": "x"}]
        p = longform.build_chapter_prompt(HORROR, "t", chapters, 0)
        self.assertIn(str(HORROR["format"]["words_per_chapter"]), p)

    def test_later_chapters_get_later_beats(self):
        chapters = [{"summary": f"c{i}"} for i in range(8)]
        first = longform.build_chapter_prompt(HORROR, "t", chapters, 0)
        last = longform.build_chapter_prompt(HORROR, "t", chapters, 7)
        self.assertIn("প্রটাগোনিস্ট", first)
        self.assertIn("ওপেন এন্ডিং", last)


class AssembleTests(unittest.TestCase):
    def test_chapters_are_joined_with_blank_lines(self):
        out = longform.assemble({"title": "t", "tags": ["#a", " b "]}, ["প্রথম", "দ্বিতীয়"])
        self.assertEqual(out["script"], "প্রথম\n\nদ্বিতীয়")
        self.assertEqual(out["tags"], ["a", "b"])
        self.assertEqual(out["chapters_written"], 2)

    def test_empty_chapters_are_skipped(self):
        out = longform.assemble({}, ["", "  ", "আসল"])
        self.assertEqual(out["script"], "আসল")


class GenerateLongformTests(unittest.TestCase):
    def _fake_generate(self, outline, chapter_texts):
        """A stand-in for the Gemini callable, recording what it was asked."""
        calls = []
        state = {"i": 0}

        def generate(prompt, json_mode=False):
            calls.append({"prompt": prompt, "json_mode": json_mode})
            if json_mode:
                return outline
            text = chapter_texts[state["i"]] if state["i"] < len(chapter_texts) else ""
            state["i"] += 1
            return text

        return generate, calls

    def test_full_flow(self):
        outline = json.dumps({
            "title": "গেঁওখালির মাঠ",
            "description": "সাসপেন্স",
            "tags": ["#horror"],
            "chapters": [{"summary": f"অধ্যায় {i}"} for i in range(3)],
        })
        generate, calls = self._fake_generate(outline, ["অংশ এক", "অংশ দুই", "অংশ তিন"])
        result = longform.generate_longform_script(
            category="horror", config=HORROR, ep_num=1, genre="horror", generate=generate
        )
        self.assertIsNotNone(result)
        self.assertEqual(result["title"], "গেঁওখালির মাঠ")
        self.assertEqual(result["script"], "অংশ এক\n\nঅংশ দুই\n\nঅংশ তিন")
        self.assertEqual(result["chapters_written"], 3)
        self.assertEqual(result["chapters_planned"], 3)
        # one outline call + one call per chapter
        self.assertEqual(len(calls), 4)
        self.assertTrue(calls[0]["json_mode"])
        self.assertFalse(calls[1]["json_mode"])

    def test_each_chapter_sees_the_previous_tail(self):
        outline = json.dumps({
            "title": "t",
            "chapters": [{"summary": "a"}, {"summary": "b"}],
        })
        generate, calls = self._fake_generate(outline, ["প্রথম অধ্যায়ের শেষাংশ", "দ্বিতীয়"])
        longform.generate_longform_script(
            category="horror", config=HORROR, ep_num=1, genre="horror", generate=generate
        )
        self.assertIn("প্রথম অধ্যায়ের শেষাংশ", calls[2]["prompt"])

    def test_markdown_fenced_outline_is_accepted(self):
        outline = "```json\n" + json.dumps({
            "title": "t", "chapters": [{"summary": "a"}],
        }) + "\n```"
        generate, _ = self._fake_generate(outline, ["লেখা"])
        result = longform.generate_longform_script(
            category="horror", config=HORROR, ep_num=1, genre="horror", generate=generate
        )
        self.assertIsNotNone(result)
        self.assertEqual(result["script"], "লেখা")

    def test_chapter_heading_is_stripped(self):
        outline = json.dumps({"title": "t", "chapters": [{"summary": "a"}]})
        generate, _ = self._fake_generate(outline, ["অধ্যায় 1:\nআসল লেখা"])
        result = longform.generate_longform_script(
            category="horror", config=HORROR, ep_num=1, genre="horror", generate=generate
        )
        self.assertEqual(result["script"], "আসল লেখা")

    def test_empty_outline_returns_none(self):
        generate, _ = self._fake_generate("", [])
        self.assertIsNone(longform.generate_longform_script(
            category="horror", config=HORROR, ep_num=1, genre="horror", generate=generate
        ))

    def test_unparseable_outline_returns_none(self):
        generate, _ = self._fake_generate("not json at all", [])
        self.assertIsNone(longform.generate_longform_script(
            category="horror", config=HORROR, ep_num=1, genre="horror", generate=generate
        ))

    def test_outline_without_chapters_returns_none(self):
        generate, _ = self._fake_generate(json.dumps({"title": "t"}), [])
        self.assertIsNone(longform.generate_longform_script(
            category="horror", config=HORROR, ep_num=1, genre="horror", generate=generate
        ))

    def test_all_chapters_empty_returns_none(self):
        outline = json.dumps({"title": "t", "chapters": [{"summary": "a"}, {"summary": "b"}]})
        generate, _ = self._fake_generate(outline, ["", ""])
        self.assertIsNone(longform.generate_longform_script(
            category="horror", config=HORROR, ep_num=1, genre="horror", generate=generate
        ))

    def test_one_failed_chapter_does_not_lose_the_story(self):
        outline = json.dumps({"title": "t", "chapters": [{"summary": "a"}, {"summary": "b"}]})
        generate, _ = self._fake_generate(outline, ["আসল লেখা", ""])
        result = longform.generate_longform_script(
            category="horror", config=HORROR, ep_num=1, genre="horror", generate=generate
        )
        self.assertEqual(result["script"], "আসল লেখা")
        self.assertEqual(result["chapters_written"], 1)

    def test_unusable_chapter_entries_are_dropped(self):
        outline = json.dumps({
            "title": "t",
            "chapters": [{"summary": "a"}, "garbage", {}, {"title": "শুধু নাম"}],
        })
        generate, calls = self._fake_generate(outline, ["১", "২"])
        result = longform.generate_longform_script(
            category="horror", config=HORROR, ep_num=1, genre="horror", generate=generate
        )
        # only the two real chapters get a call each
        self.assertEqual(len(calls), 3)
        self.assertEqual(result["chapters_planned"], 2)


if __name__ == "__main__":
    unittest.main()


class GuardrailPropagationTests(unittest.TestCase):
    def test_outline_prompt_carries_guardrails(self):
        p = longform.build_outline_prompt("horror", HORROR, 15, "horror")
        self.assertIn("কঠোর নিয়ম", p)
        self.assertIn(HORROR["guardrails"][0], p)

    def test_chapter_prompt_carries_guardrails(self):
        chapters = [{"summary": "a"}]
        p = longform.build_chapter_prompt(HORROR, "t", chapters, 0)
        self.assertIn("কঠোর নিয়ম", p)

    def test_missing_guardrails_are_tolerated(self):
        cfg = {"format": {"duration_sec_range": [600, 1200]}}
        self.assertEqual(longform._guardrail_lines(cfg), [])
        self.assertNotIn("কঠোর নিয়ম", longform.build_outline_prompt("x", cfg, 1, "g"))
