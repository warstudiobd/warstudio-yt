import importlib.util
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "thumbnail.py"
SPEC = importlib.util.spec_from_file_location("thumbnail", SCRIPT)
thumbnail = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(thumbnail)

FONT = thumbnail.find_font()


class FontTests(unittest.TestCase):
    def test_font_is_discoverable(self):
        # A missing font must degrade to None, never raise.
        self.assertTrue(FONT is None or Path(FONT).is_file())

    @unittest.skipUnless(FONT, "no Bengali font available")
    def test_find_font_is_stable(self):
        self.assertEqual(thumbnail.find_font(), FONT)


class ShapingTests(unittest.TestCase):
    """Bengali only renders correctly through a real shaper."""

    @unittest.skipUnless(FONT, "no Bengali font available")
    def test_conjuncts_are_formed(self):
        # 'ক্ষ' is three code points but one visual glyph; an unshaped renderer
        # would emit three glyphs and show a broken conjunct.
        infos, _ = thumbnail._shape("ক্ষ", FONT, 64)
        self.assertEqual(len(infos), 1)

    @unittest.skipUnless(FONT, "no Bengali font available")
    def test_plain_text_has_positive_width(self):
        self.assertGreater(thumbnail.measure("শেরু ভাই", FONT, 64), 0)

    @unittest.skipUnless(FONT, "no Bengali font available")
    def test_wrap_respects_max_width(self):
        text = "শেরু ভাইয়ের নতুন কাণ্ড ব্রিজ ভেঙে গেল কিন্তু তিন সেকেন্ডে বানিয়ে ফেলল"
        limit = 400
        for line in thumbnail.wrap(text, FONT, 60, limit):
            self.assertLessEqual(thumbnail.measure(line, FONT, 60), limit + 1)

    @unittest.skipUnless(FONT, "no Bengali font available")
    def test_wrap_never_drops_words(self):
        text = "এক দুই তিন চার পাঁচ ছয় সাত আট নয় দশ"
        joined = " ".join(thumbnail.wrap(text, FONT, 48, 300)).split()
        self.assertEqual(joined, text.split())


class BuildThumbnailTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def _out(self, name):
        return Path(self.tmp.name) / name

    @unittest.skipUnless(FONT, "no Bengali font available")
    def test_horizontal_card(self):
        from PIL import Image

        path = thumbnail.build_thumbnail(
            "গেঁওখালির মাঠ", "horror", self._out("h.jpg"),
            width=1280, height=720, episode=15,
        )
        self.assertIsNotNone(path)
        with Image.open(path) as im:
            self.assertEqual(im.size, (1280, 720))

    @unittest.skipUnless(FONT, "no Bengali font available")
    def test_vertical_card_for_shorts(self):
        from PIL import Image

        path = thumbnail.build_thumbnail(
            "শেরু ভাইয়ের নতুন কাণ্ড", "kids_sheru", self._out("v.jpg"),
            width=1080, height=1920, episode=3,
        )
        self.assertIsNotNone(path)
        with Image.open(path) as im:
            self.assertEqual(im.size, (1080, 1920))

    @unittest.skipUnless(FONT, "no Bengali font available")
    def test_long_title_stays_inside_the_card(self):
        from PIL import Image

        long_title = (
            "শেরু ভাইয়ের নতুন কাণ্ড! ব্রিজ ভেঙে গেল কিন্তু তিন সেকেন্ডে "
            "বানিয়ে ফেলল এবং সবাই অবাক হয়ে গেল"
        )
        for name, w, h in (("h", 1280, 720), ("v", 1080, 1920)):
            path = thumbnail.build_thumbnail(
                long_title, "kids_sheru", self._out(f"long_{name}.jpg"),
                width=w, height=h, episode=99,
            )
            self.assertIsNotNone(path)
            with Image.open(path) as im:
                self.assertEqual(im.size, (w, h))
                # A blank or near-blank card means the text never drew.
                greys = list(im.convert("L").getdata())
                self.assertGreater(max(greys) - min(greys), 60, f"{name} card looks blank")

    @unittest.skipUnless(FONT, "no Bengali font available")
    def test_unknown_category_falls_back(self):
        self.assertIs(thumbnail.style_for("nope"), thumbnail.DEFAULT_STYLE)

    @unittest.skipUnless(FONT, "no Bengali font available")
    def test_empty_title_still_renders(self):
        path = thumbnail.build_thumbnail("", "horror", self._out("empty.jpg"))
        self.assertIsNotNone(path)
        self.assertTrue(Path(path).is_file())

    def test_missing_font_returns_none(self):
        # With no font available the builder must degrade, not crash.
        original = thumbnail.find_font
        try:
            thumbnail.find_font = lambda: None
            self.assertIsNone(
                thumbnail.build_thumbnail("টাইটেল", "horror", self._out("none.jpg"))
            )
        finally:
            thumbnail.find_font = original


if __name__ == "__main__":
    unittest.main()
