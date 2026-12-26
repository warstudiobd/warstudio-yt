import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "bundle.py"
SPEC = importlib.util.spec_from_file_location("bundle", SCRIPT)
bundle = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(bundle)

STAMP = "20261225_101500"


def make_report(**overrides):
    kwargs = dict(
        episode=15, category="horror", genre="horror", stamp=STAMP,
        video_file=f"video_{STAMP}.mp4", title="গেঁওখালির মাঠ",
        thumbnail_file=f"thumb_{STAMP}.jpg", generated_at="2026-12-25T10:15:00",
        youtube_ok=False, youtube_detail="token.json পাওয়া যায়নি",
        facebook_ok=False, facebook_detail="FB_PAGE_TOKEN সেট করা নেই",
    )
    kwargs.update(overrides)
    return bundle.build_report(**kwargs)


class BuildReportTests(unittest.TestCase):
    def test_both_failed_requires_manual_upload(self):
        r = make_report()
        self.assertTrue(r["manual_upload_required"])
        self.assertIn("next_step", r)
        self.assertIn("ম্যানুয়ালি আপলোড", r["next_step"])

    def test_one_success_is_enough(self):
        for yt, fb in ((True, False), (False, True), (True, True)):
            with self.subTest(yt=yt, fb=fb):
                r = make_report(youtube_ok=yt, facebook_ok=fb)
                self.assertFalse(r["manual_upload_required"])
                self.assertNotIn("next_step", r)

    def test_platform_details_are_kept(self):
        r = make_report()
        self.assertFalse(r["uploads"]["youtube"]["ok"])
        self.assertEqual(r["uploads"]["youtube"]["detail"], "token.json পাওয়া যায়নি")
        self.assertFalse(r["uploads"]["facebook"]["ok"])

    def test_thumbnail_can_be_absent(self):
        r = make_report(thumbnail_file=None)
        self.assertIsNone(r["thumbnail_file"])

    def test_report_is_json_serialisable(self):
        json.dumps(make_report(), ensure_ascii=False)


class WriteBundleTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def _write(self, **overrides):
        kwargs = dict(
            title="গেঁওখালির মাঠ",
            description="সাসপেন্স ভরা বর্ণনা\n\n#horror",
            hashtags=["#horror", "#bangla"],
            report=make_report(),
        )
        kwargs.update(overrides)
        return bundle.write_bundle(self.tmp.name, STAMP, **kwargs)

    def test_writes_all_four_files(self):
        written = self._write()
        self.assertEqual(set(written), {"title", "description", "hashtags", "report"})
        for path in written.values():
            self.assertTrue(Path(path).is_file())

    def test_file_names_match_the_workflow_globs(self):
        self._write()
        names = {p.name for p in Path(self.tmp.name).iterdir()}
        self.assertEqual(names, {
            f"title_{STAMP}.txt",
            f"description_{STAMP}.txt",
            f"hashtags_{STAMP}.txt",
            f"report_{STAMP}.json",
        })

    def test_contents_are_written_verbatim(self):
        self._write()
        out = Path(self.tmp.name)
        self.assertEqual((out / f"title_{STAMP}.txt").read_text(encoding="utf-8"), "গেঁওখালির মাঠ")
        self.assertEqual(
            (out / f"hashtags_{STAMP}.txt").read_text(encoding="utf-8"),
            "#horror\n#bangla",
        )

    def test_report_round_trips(self):
        self._write()
        raw = (Path(self.tmp.name) / f"report_{STAMP}.json").read_text(encoding="utf-8")
        parsed = json.loads(raw)
        self.assertEqual(parsed["episode"], 15)
        self.assertTrue(parsed["manual_upload_required"])

    def test_bangla_is_not_escaped(self):
        self._write()
        raw = (Path(self.tmp.name) / f"title_{STAMP}.txt").read_bytes()
        self.assertIn("গেঁওখালির".encode("utf-8"), raw)

    def test_creates_missing_directory(self):
        nested = Path(self.tmp.name) / "a" / "b"
        written = bundle.write_bundle(
            nested, STAMP, title="t", description="d", hashtags=[], report=make_report()
        )
        self.assertEqual(len(written), 4)
        self.assertTrue(all(Path(p).is_file() for p in written.values()))


class FormatSummaryTests(unittest.TestCase):
    def test_names_both_platforms(self):
        text = bundle.format_summary(make_report())
        self.assertIn("YouTube", text)
        self.assertIn("Facebook", text)

    def test_shows_failure_marks(self):
        text = bundle.format_summary(make_report())
        self.assertIn("❌ হয়নি", text)
        self.assertIn("ম্যানুয়াল আপলোড দরকার", text)

    def test_success_marks_when_uploaded(self):
        text = bundle.format_summary(make_report(youtube_ok=True, facebook_ok=True))
        self.assertIn("✅ হয়েছে", text)
        self.assertNotIn("ম্যানুয়াল আপলোড দরকার", text)

    def test_missing_thumbnail_is_shown(self):
        text = bundle.format_summary(make_report(thumbnail_file=None))
        self.assertIn("তৈরি হয়নি", text)

    def test_includes_episode_and_video(self):
        text = bundle.format_summary(make_report())
        self.assertIn("এপিসোড 15", text)
        self.assertIn(f"video_{STAMP}.mp4", text)


if __name__ == "__main__":
    unittest.main()


class ShortReasonTests(unittest.TestCase):
    def test_returns_the_last_meaningful_line(self):
        out = "Traceback (most recent call last):\n  File 'x.py', line 1\nFileNotFoundError: token.json"
        self.assertEqual(bundle.short_reason(out), "FileNotFoundError: token.json")

    def test_ignores_trailing_blank_lines(self):
        self.assertEqual(bundle.short_reason("first\nlast\n\n\n"), "last")

    def test_empty_input_is_explained(self):
        self.assertIn("বিস্তারিত", bundle.short_reason(""))
        self.assertIn("বিস্তারিত", bundle.short_reason("   \n\n"))

    def test_long_reasons_are_truncated(self):
        out = "x" * 500
        got = bundle.short_reason(out, limit=50)
        self.assertEqual(len(got), 51)  # 50 chars + ellipsis
        self.assertTrue(got.endswith("…"))

    def test_multiline_output_keeps_only_the_verdict(self):
        out = "Uploading... 10%\nUploading... 90%\nHttpError: quotaExceeded"
        self.assertEqual(bundle.short_reason(out), "HttpError: quotaExceeded")


class DurationTests(unittest.TestCase):
    def test_formats_minutes_and_seconds(self):
        self.assertEqual(bundle._format_duration(754), "12:34")
        self.assertEqual(bundle._format_duration(59), "0:59")
        self.assertEqual(bundle._format_duration(3600), "60:00")

    def test_missing_duration_is_a_dash(self):
        self.assertEqual(bundle._format_duration(None), "—")
        self.assertEqual(bundle._format_duration(0), "—")

    def test_report_carries_duration_and_word_count(self):
        r = make_report(duration_sec=754.4, word_count=2080)
        self.assertEqual(r["duration_sec"], 754.4)
        self.assertEqual(r["word_count"], 2080)

    def test_summary_shows_the_duration(self):
        text = bundle.format_summary(make_report(duration_sec=754))
        self.assertIn("12:34", text)

    def test_longform_duration_is_reported(self):
        # The whole point of the horror config is a 10-20 minute video.
        r = make_report(duration_sec=1200)
        self.assertEqual(bundle._format_duration(r["duration_sec"]), "20:00")


class ShortReasonChainedTests(unittest.TestCase):
    """A multi-line exception message must survive, not collapse to its last line."""

    def test_keeps_the_whole_exception_message(self):
        err = (
            "Traceback (most recent call last):\n"
            '  File "upload.py", line 20, in get_youtube_service\n'
            "ValueError: bad format\n"
            "\n"
            "The above exception was the direct cause of the following exception:\n"
            "\n"
            "Traceback (most recent call last):\n"
            '  File "upload.py", line 21, in get_youtube_service\n'
            "RuntimeError: token.json এর ফরম্যাট ঠিক নয়\n"
            "প্রয়োজনীয় ক্ষেত্র: refresh_token, client_id, client_secret\n"
            "যাচাই: python check_credentials.py --token token.json\n"
        )
        got = bundle.short_reason(err)
        self.assertTrue(got.startswith("RuntimeError: token.json এর ফরম্যাট ঠিক নয়"))
        self.assertIn("refresh_token", got)
        self.assertIn("check_credentials.py", got)
        # The chained ValueError and the traceback frames are noise here.
        self.assertNotIn("Traceback", got)

    def test_uses_the_last_exception_when_chained(self):
        err = "ValueError: first\n\nThe above exception was the direct cause:\nRuntimeError: second"
        self.assertTrue(bundle.short_reason(err).startswith("RuntimeError: second"))

    def test_single_line_exception_is_unchanged(self):
        self.assertEqual(bundle.short_reason("HttpError: quotaExceeded"), "HttpError: quotaExceeded")

    def test_dotted_exception_type_matches(self):
        self.assertTrue(bundle.short_reason("google.auth.exceptions.RefreshError: invalid_grant")
                        .startswith("google.auth.exceptions.RefreshError"))

    def test_plain_output_without_exception_falls_back_to_last_line(self):
        self.assertEqual(bundle.short_reason("step one\nstep two"), "step two")
