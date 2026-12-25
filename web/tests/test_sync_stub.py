import importlib.util
import json
import os
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "sync_stub.py"
SPEC = importlib.util.spec_from_file_location("sync_stub", SCRIPT)
sync_stub = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(sync_stub)


class FakeResponse:
    def __init__(self, body):
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return json.dumps(self.body).encode("utf-8")


class SyncStubTests(unittest.TestCase):
    def test_upsert_posts_one_validated_row_with_merge_preference(self):
        payload = {
            "episode_number": 7,
            "title": "A Test Episode",
            "platform": "youtube",
            "duration_sec": 90,
        }
        expected = {**payload, "id": "00000000-0000-4000-8000-000000000001", "status": "queued"}
        env = {"SUPABASE_URL": "https://example.supabase.co/", "SUPABASE_SERVICE_ROLE_KEY": "test-only-key"}
        with patch.dict(os.environ, env, clear=False), patch.object(sync_stub.request, "urlopen", return_value=FakeResponse([expected])) as urlopen:
            result = sync_stub.upsert_video(payload)
        self.assertEqual(result["id"], expected["id"])
        req = urlopen.call_args.args[0]
        self.assertEqual(req.full_url, "https://example.supabase.co/rest/v1/videos?on_conflict=id")
        self.assertEqual(req.headers["Authorization"], "Bearer test-only-key")
        self.assertEqual(req.headers["Prefer"], "resolution=merge-duplicates,return=representation")
        sent = json.loads(req.data.decode("utf-8"))
        self.assertEqual(sent["episode_number"], 7)
        self.assertEqual(sent["status"], "queued")

    def test_upsert_requires_server_environment(self):
        with patch.dict(os.environ, {"SUPABASE_URL": "", "SUPABASE_SERVICE_ROLE_KEY": ""}, clear=False):
            with self.assertRaisesRegex(RuntimeError, "SUPABASE_URL"):
                sync_stub.upsert_video({"episode_number": 1, "title": "Test", "platform": "youtube"})

    def test_upsert_defaults_category_and_accepts_kids_sheru(self):
        payload = {"episode_number": 2, "title": "Sheru", "platform": "youtube"}
        row = {**payload, "id": "00000000-0000-4000-8000-000000000002", "status": "queued"}
        env = {"SUPABASE_URL": "https://example.supabase.co/", "SUPABASE_SERVICE_ROLE_KEY": "test-only-key"}
        with patch.dict(os.environ, env, clear=False), patch.object(sync_stub.request, "urlopen", return_value=FakeResponse([row])) as urlopen:
            sync_stub.upsert_video(payload)
        self.assertEqual(json.loads(urlopen.call_args.args[0].data.decode("utf-8"))["category"], "horror")

        with patch.dict(os.environ, env, clear=False), patch.object(sync_stub.request, "urlopen", return_value=FakeResponse([row])) as urlopen:
            sync_stub.upsert_video({**payload, "category": "kids_sheru"})
        self.assertEqual(json.loads(urlopen.call_args.args[0].data.decode("utf-8"))["category"], "kids_sheru")

    def test_upsert_rejects_unknown_category(self):
        with self.assertRaisesRegex(ValueError, "category"):
            sync_stub.upsert_video({"episode_number": 1, "title": "Test", "platform": "youtube", "category": "sports"})

    def test_upsert_rejects_invalid_platform_and_unknown_fields(self):
        with self.assertRaisesRegex(ValueError, "platform"):
            sync_stub.upsert_video({"episode_number": 1, "title": "Test", "platform": "tiktok"})
        with self.assertRaisesRegex(ValueError, "Unsupported"):
            sync_stub.upsert_video({"episode_number": 1, "title": "Test", "platform": "youtube", "secret": "no"})


if __name__ == "__main__":
    unittest.main()
