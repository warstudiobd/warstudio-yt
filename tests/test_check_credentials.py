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


class DiagnosisTests(unittest.TestCase):
    """The report must name what was actually pasted, not just that it is wrong."""

    def test_service_account_key_is_identified(self):
        sa = {"type": "service_account", "project_id": "p", "private_key": "k",
              "client_email": "x@p.iam.gserviceaccount.com", "client_id": "1"}
        ok, msgs = cc.check_token_json(json.dumps(sa))
        self.assertFalse(ok)
        joined = " ".join(msgs)
        self.assertIn("service account", joined)
        self.assertIn("OAuth consent", joined)

    def test_bare_access_token_is_identified(self):
        ok, msgs = cc.check_token_json(
            json.dumps({"access_token": "ya29.x", "expires_in": 3599, "token_type": "Bearer"})
        )
        self.assertFalse(ok)
        self.assertIn("access token", " ".join(msgs))

    def test_present_keys_are_listed(self):
        ok, msgs = cc.check_token_json(json.dumps({"token": "x", "token_uri": "y"}))
        joined = " ".join(msgs)
        self.assertIn("পাওয়া গেল কীগুলো", joined)
        self.assertIn("token_uri", joined)

    def test_key_names_are_not_secret_values(self):
        ok, msgs = cc.check_token_json(json.dumps(GOOD_TOKEN))
        joined = " ".join(msgs)
        for secret in ("ya29.secret-access-token", "1//secret-refresh", "GOCSPX-secret"):
            self.assertNotIn(secret, joined)

    def test_long_key_list_is_truncated(self):
        data = {f"field_{i}": "v" for i in range(30)}
        data.update({"refresh_token": "r", "client_id": "i", "client_secret": "s"})
        _, msgs = cc.check_token_json(json.dumps(data))
        self.assertIn("…", " ".join(msgs))
