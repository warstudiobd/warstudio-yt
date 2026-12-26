import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "check_credentials.py"
SPEC = importlib.util.spec_from_file_location("check_credentials", SCRIPT)
cc = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(cc)

GOOD_TOKEN = {
    "token": "ya29.secret-access-token",
    "refresh_token": "1//secret-refresh",
    "token_uri": "https://oauth2.googleapis.com/token",
    "client_id": "123-abc.apps.googleusercontent.com",
    "client_secret": "GOCSPX-secret",
    "scopes": ["https://www.googleapis.com/auth/youtube.upload"],
    "expiry": "2026-12-26T10:00:00Z",
}


class TokenJsonTests(unittest.TestCase):
    def test_valid_token_passes(self):
        ok, _ = cc.check_token_json(json.dumps(GOOD_TOKEN))
        self.assertTrue(ok)

    def test_missing_refresh_token_is_reported(self):
        bad = {k: v for k, v in GOOD_TOKEN.items() if k != "refresh_token"}
        ok, msgs = cc.check_token_json(json.dumps(bad))
        self.assertFalse(ok)
        self.assertIn("refresh_token", " ".join(msgs))

    def test_missing_all_required_fields_is_reported(self):
        ok, msgs = cc.check_token_json(json.dumps({"token": "x"}))
        self.assertFalse(ok)
        joined = " ".join(msgs)
        for field in ("refresh_token", "client_id", "client_secret"):
            self.assertIn(field, joined)

    def test_client_secret_file_is_identified(self):
        # The most common mistake: pasting the Google Cloud OAuth client file.
        ok, msgs = cc.check_token_json(json.dumps({"installed": {"client_id": "x"}}))
        self.assertFalse(ok)
        self.assertIn("client_secret", " ".join(msgs))

    def test_web_wrapper_is_identified(self):
        ok, msgs = cc.check_token_json(json.dumps({"web": {"client_id": "x"}}))
        self.assertFalse(ok)

    def test_empty_input_is_rejected(self):
        ok, _ = cc.check_token_json("")
        self.assertFalse(ok)

    def test_broken_json_is_rejected(self):
        ok, msgs = cc.check_token_json('{"token": "x"')
        self.assertFalse(ok)
        self.assertIn("JSON", " ".join(msgs))

    def test_surrounding_quotes_are_stripped(self):
        ok, msgs = cc.check_token_json('"' + json.dumps(GOOD_TOKEN) + '"')
        self.assertTrue(ok)
        self.assertIn("কোটেশন", " ".join(msgs))

    def test_non_object_json_is_rejected(self):
        ok, _ = cc.check_token_json("[1,2,3]")
        self.assertFalse(ok)

    def test_never_leaks_secret_values(self):
        ok, msgs = cc.check_token_json(json.dumps(GOOD_TOKEN))
        joined = " ".join(msgs)
        for secret in ("ya29.secret-access-token", "1//secret-refresh", "GOCSPX-secret"):
            self.assertNotIn(secret, joined)


class FbTokenTests(unittest.TestCase):
    def test_long_token_passes(self):
        ok, _ = cc.check_fb_token("EAAH" + "x" * 120)
        self.assertTrue(ok)

    def test_empty_is_rejected(self):
        ok, msgs = cc.check_fb_token("")
        self.assertFalse(ok)
        self.assertIn("FB_PAGE_TOKEN", " ".join(msgs))

    def test_bearer_prefix_is_flagged(self):
        ok, msgs = cc.check_fb_token("Bearer " + "EAAH" + "x" * 120)
        self.assertFalse(ok)
        self.assertIn("Bearer", " ".join(msgs))

    def test_truncated_token_is_flagged(self):
        ok, msgs = cc.check_fb_token("abc123")
        self.assertFalse(ok)
        self.assertIn("ছোট", " ".join(msgs))

    def test_surrounding_quotes_are_flagged(self):
        ok, msgs = cc.check_fb_token('"EAAH' + "x" * 120 + '"')
        self.assertFalse(ok)


if __name__ == "__main__":
    unittest.main()
