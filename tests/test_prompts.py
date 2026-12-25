import json
import unittest
from pathlib import Path

PROMPTS = Path(__file__).resolve().parents[1] / "prompts"


def load(name: str) -> dict:
    return json.loads((PROMPTS / name).read_text(encoding="utf-8"))


class HorrorLongformTests(unittest.TestCase):
    """The horror channel now renders 10-20 minute stories, not shorts."""

    @classmethod
    def setUpClass(cls):
        cls.cfg = load("horror.json")

    def test_duration_is_longform(self):
        lo, hi = self.cfg["format"]["duration_sec_range"]
        self.assertGreaterEqual(lo, 600, "horror must be at least 10 minutes")
        self.assertGreaterEqual(hi, 1200, "horror must allow up to 20 minutes")
        self.assertGreater(lo, 60)

    def test_word_budget_matches_duration(self):
        lo, hi = self.cfg["format"]["target_words"]
        # ~2.5 words/sec of Bangla narration keeps the two ranges consistent.
        self.assertGreaterEqual(lo, 1200)
        self.assertLessEqual(hi, 4000)

    def test_structure_has_the_full_narrative_arc(self):
        steps = self.cfg["structure_template"]
        self.assertEqual(len(steps), 17)
        joined = " ".join(steps)
        # The proven beats: warnings, scepticism, escalating scares, open ending.
        for beat in ("প্রটাগোনিস্ট", "সতর্কতা ১", "সতর্কতা ৪", "প্রতারণা",
                     "ভয় ১", "ভয় ২", "ভয় ৩", "ক্লাইম্যাক্স", "ওপেন এন্ডিং"):
            self.assertIn(beat, joined, f"missing narrative beat: {beat}")

    def test_four_warnings_before_the_scares(self):
        steps = self.cfg["structure_template"]
        warnings = [i for i, s in enumerate(steps) if "সতর্কতা" in s]
        scares = [i for i, s in enumerate(steps) if "ভয়" in s]
        self.assertEqual(len(warnings), 4)
        self.assertEqual(len(scares), 3)
        self.assertLess(max(warnings), min(scares), "warnings must precede the scares")

    def test_rationalisation_between_scares(self):
        # The technique that keeps viewers watching: doubt, then another scare.
        steps = self.cfg["structure_template"]
        for scare in ("ভয় ১", "ভয় ২"):
            idx = next(i for i, s in enumerate(steps) if scare in s)
            self.assertIn("যুক্তি", steps[idx + 1])

    def test_hashtags_are_plentiful(self):
        self.assertGreaterEqual(len(self.cfg["hashtags"]), 15)

    def test_description_template_carries_cta_and_disclaimer(self):
        tpl = self.cfg["description_template"]
        self.assertIn("পুরো গল্পটি শেষ পর্যন্ত দেখুন", tpl)
        self.assertIn("Subscribe", tpl)
        self.assertIn("DISCLAIMER", tpl)
        self.assertIn("15+", tpl)

    def test_output_contract_covers_upload_metadata(self):
        contract = self.cfg["output_contract"]
        for key in ("title", "script", "description", "tags"):
            self.assertIn(key, contract)


class SheruBhaiShortsTests(unittest.TestCase):
    """Sheru Bhai shorts run 15s-1min and are dialogue driven."""

    @classmethod
    def setUpClass(cls):
        cls.cfg = load("kids_sheru_shorts.json")

    def test_duration_is_shorts_range(self):
        lo, hi = self.cfg["format"]["duration_sec_range"]
        self.assertEqual(lo, 15)
        self.assertEqual(hi, 60)
        self.assertLess(hi, 90, "must stay inside Shorts/Reels limits")

    def test_word_budget_is_short(self):
        lo, hi = self.cfg["format"]["target_words"]
        self.assertLessEqual(hi, 300)

    def test_structure_is_dialogue_driven(self):
        steps = self.cfg["structure_template"]
        self.assertEqual(len(steps), 7)
        joined = " ".join(steps)
        for beat in ("হুক", "ডায়ালগ", "সমস্যা", "সমাধান", "কাউন্টডাউন", "পে-অফ"):
            self.assertIn(beat, joined, f"missing short beat: {beat}")

    def test_countdown_precedes_the_payoff(self):
        steps = self.cfg["structure_template"]
        countdown = next(i for i, s in enumerate(steps) if "কাউন্টডাউন" in s)
        payoff = next(i for i, s in enumerate(steps) if "পে-অফ" in s)
        self.assertLess(countdown, payoff)

    def test_family_safe(self):
        self.assertEqual(self.cfg["audience"], "kids_family_safe")
        self.assertIn("safe_for_children", self.cfg["format"]["tone"])

    def test_vertical_format(self):
        self.assertEqual(self.cfg["format"]["aspect_ratio"], "9:16")

    def test_output_contract_covers_upload_metadata(self):
        for key in ("title", "script", "description", "tags"):
            self.assertIn(key, self.cfg["output_contract"])


class ConfigShapeTests(unittest.TestCase):
    """Both configs must expose the fields run_daily.py reads."""

    def test_every_config_has_required_sections(self):
        for name in ("horror.json", "kids_sheru_shorts.json"):
            cfg = load(name)
            for key in ("channel", "language", "format", "commands", "hashtags",
                        "structure_template", "output_contract"):
                self.assertIn(key, cfg, f"{name} missing {key}")
            self.assertIn("/idea", cfg["commands"])

    def test_all_configs_are_valid_utf8_json(self):
        for path in PROMPTS.glob("*.json"):
            with self.subTest(path=path.name):
                json.loads(path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()


class GuardrailTests(unittest.TestCase):
    """Content rules that keep each channel on-brand."""

    def test_both_configs_declare_guardrails(self):
        for name in ("horror.json", "kids_sheru_shorts.json"):
            cfg = load(name)
            self.assertTrue(cfg.get("guardrails"), f"{name} has no guardrails")

    def test_kids_channel_forbids_scary_content(self):
        rules = " ".join(load("kids_sheru_shorts.json")["guardrails"])
        for banned in ("ভূত", "রক্ত", "অশ্লীল"):
            self.assertIn(banned, rules, f"kids guardrails must ban {banned}")

    def test_kids_channel_keeps_the_moral(self):
        rules = " ".join(load("kids_sheru_shorts.json")["guardrails"])
        self.assertIn("শিক্ষা", rules)

    def test_horror_channel_requires_fiction_and_open_ending(self):
        rules = " ".join(load("horror.json")["guardrails"])
        self.assertIn("কাল্পনিক", rules)
        self.assertIn("ওপেন এন্ডিং", rules)

    def test_kids_idea_command_is_also_guarded(self):
        idea = load("kids_sheru_shorts.json")["commands"]["/idea"]
        self.assertIn("ভূত", idea)
