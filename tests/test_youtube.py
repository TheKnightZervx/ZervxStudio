import datetime
import json
import os
import tempfile
import threading
import unittest
import urllib.parse
import urllib.request
from pathlib import Path
from unittest import mock

from zervx_ai_editor.youtube import client as yt
from zervx_ai_editor.youtube.tokens import TokenStore, YouTubeError


def fake_store(path):
    return TokenStore(path, lambda d: d[::-1], lambda d: d[::-1])


class YouTubeTests(unittest.TestCase):
    """Uses a stand-in for Google's servers; no real account is contacted."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.store = fake_store(self.root / "token.bin")
        self.store.save({"access_token": "a", "expires_at": 9e12})
        self.video = self.root / "v.mp4"
        self.video.write_bytes(b"x" * 10)

    def tearDown(self):
        self.temp.cleanup()

    def test_token_store_rejects_malformed_decrypted_data(self):
        invalid_payloads = (
            b"[]",
            b"{}",
            b'{"access_token": "", "expires_at": 1}',
            b'{"access_token": "valid", "expires_at": NaN}',
            b'{"access_token": "valid", "refresh_token": 7, "expires_at": 1}',
        )
        for payload in invalid_payloads:
            with self.subTest(payload=payload):
                path = self.root / "malformed-token.bin"
                path.write_bytes(payload[::-1])
                with self.assertRaises(YouTubeError):
                    fake_store(path).load()

    def test_token_store_rejects_invalid_data_before_encryption(self):
        invalid_tokens = (
            [],
            {},
            {"access_token": ""},
            {"access_token": "valid", "expires_at": float("inf")},
            {"access_token": "valid", "expires_at": 10 ** 1000},
            {"access_token": "valid", "refresh_token": 4},
        )
        for token in invalid_tokens:
            with self.subTest(token=token), self.assertRaises(YouTubeError):
                fake_store(self.root / "invalid-token.bin").save(token)

    def test_token_store_rejects_oversized_ciphertext(self):
        path = self.root / "large-token.bin"
        path.write_bytes(b"x" * (TokenStore.MAX_TOKEN_BYTES + 1))
        with self.assertRaises(YouTubeError):
            fake_store(path).load()

    def test_token_store_delete_removes_stale_temporary_file(self):
        path = self.root / "token.bin"
        store = fake_store(path)
        store.save({"access_token": "valid", "expires_at": 100})
        temp = path.with_name(path.name + ".tmp")
        temp.write_bytes(b"stale")
        store.delete()
        self.assertFalse(path.exists())
        self.assertFalse(temp.exists())

    def test_lists_recent_channel_uploads(self):
        replies = [
            {"items": [{"contentDetails": {"relatedPlaylists": {"uploads": "PL123"}}}]},
            {"items": [{"snippet": {"title": "My edit", "publishedAt": "2026-12-30T10:00:00Z"},
                        "contentDetails": {"videoId": "vid_123"}}]},
        ]
        calls = []

        def transport(method, url, headers, data):
            calls.append(url)
            return 200, {}, json.dumps(replies.pop(0)).encode()

        client = yt.YouTubeClient("id", "s", self.store, transport)
        videos = client.my_videos()
        self.assertEqual(videos, [{
            "video_id": "vid_123", "title": "My edit",
            "published_at": "2026-12-30T10:00:00Z",
        }])
        self.assertIn("playlistItems", calls[1])
        self.assertIn("playlistId=PL123", calls[1])

    def test_video_list_limit_is_validated(self):
        client = yt.YouTubeClient("id", "s", self.store, transport=None)
        for invalid in (0, 51, True, 1.5, "10"):
            with self.subTest(limit=invalid), self.assertRaises(YouTubeError):
                client.my_videos(invalid)

    def test_upload_requires_approval_and_kids_answer(self):
        client = yt.YouTubeClient("id", "s", self.store, transport=None)
        with self.assertRaises(YouTubeError):
            client.upload(yt.Upload(self.video, "t", made_for_kids=False), approved=False)
        with self.assertRaises(YouTubeError):
            yt.Upload(self.video, "t").body()
        for invalid in ("no", 1):
            with self.subTest(made_for_kids=invalid), self.assertRaises(YouTubeError):
                yt.Upload(self.video, "t", made_for_kids=invalid).body()
        for invalid_tags in ("gaming", [1]):
            with self.subTest(tags=invalid_tags), self.assertRaises(YouTubeError):
                yt.Upload(self.video, "t", tags=invalid_tags, made_for_kids=False).body()

    def test_schedule_rules(self):
        later = datetime.datetime.now().astimezone() + datetime.timedelta(days=1)
        body = yt.Upload(self.video, "t", publish_at=later, made_for_kids=False).body()
        self.assertTrue(body["status"]["publishAt"].endswith("Z"))
        with self.assertRaises(YouTubeError):
            yt.Upload(self.video, "t", publish_at=later, privacy="public",
                      made_for_kids=False).body()

    def test_resumable_upload_recovers(self):
        replies = [(200, {"Location": "https://www.googleapis.com/upload/youtube/v3/videos?upload_id=test"}, b""), (503, {}, b""),
                   (308, {"Range": "bytes=0-3"}, b""), (201, {}, b'{"id":"abc"}')]
        sent = []

        def transport(method, url, headers, data):
            sent.append((headers.get("Content-Range"), data))
            return replies.pop(0)

        client = yt.YouTubeClient("id", "s", self.store, transport, sleep=lambda s: None)
        video_id = client.upload(yt.Upload(self.video, "t", made_for_kids=False), approved=True)
        self.assertEqual(video_id, "abc")
        self.assertEqual([r for r, _ in sent[1:]],
                         ["bytes 0-9/10", "bytes */10", "bytes 4-9/10"])

    def test_upload_rejects_untrusted_resumable_session_urls(self):
        invalid_urls = (
            "http://www.googleapis.com/upload/youtube/v3/videos?upload_id=test",
            "https://attacker.example/upload/youtube/v3/videos?upload_id=test",
            "https://www.googleapis.com.evil.example/upload/youtube/v3/videos?upload_id=test",
            "https://user@www.googleapis.com/upload/youtube/v3/videos?upload_id=test",
            "https://www.googleapis.com:444/upload/youtube/v3/videos?upload_id=test",
            "https://www.googleapis.com/upload/other?upload_id=test",
            "https://www.googleapis.com/upload/youtube/v3/videos",
        )
        for session_url in invalid_urls:
            with self.subTest(session_url=session_url):
                calls = []

                def transport(method, url, headers, data):
                    calls.append((method, url, headers))
                    return 200, {"Location": session_url}, b""

                client = yt.YouTubeClient("id", "s", self.store, transport)
                with self.assertRaises(YouTubeError):
                    client.upload(yt.Upload(self.video, "t", made_for_kids=False),
                                  approved=True)
                self.assertEqual([method for method, _, _ in calls], ["POST"])

    def test_sign_in_with_pkce(self):
        def transport(method, url, headers, data):
            fields = dict(urllib.parse.parse_qsl(data.decode()))
            self.assertTrue(fields["code_verifier"])
            return 200, {}, json.dumps({"access_token": "new", "refresh_token": "r"}).encode()

        def browser(url):
            query = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(url).query))
            self.assertEqual(query["prompt"], "consent select_account")
            self.assertEqual(query["access_type"], "offline")
            back = query["redirect_uri"] + "?code=c&state=" + query["state"]
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            threading.Thread(target=lambda: opener.open(back).read()).start()

        client = yt.YouTubeClient("id", "s", self.store, transport)
        client.connect(open_browser=browser, timeout=10)
        self.assertEqual(client.access_token(), "new")

    @unittest.skipUnless(os.name == "nt", "Windows DPAPI")
    def test_real_dpapi_encrypts(self):
        store = TokenStore(self.root / "real.bin")
        store.save({"access_token": "test-access", "refresh_token": "very-secret",
                    "expires_at": 9e12})
        self.assertNotIn(b"very-secret", store.path.read_bytes())
        self.assertEqual(store.load()["refresh_token"], "very-secret")


if __name__ == "__main__":
    unittest.main()
