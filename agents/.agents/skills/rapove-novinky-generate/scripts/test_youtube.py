import argparse
import json
import os
import re
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import requests

import youtube

GFUNK = youtube.CHANNELS["g-funk-news"]


class Reply:
    def __init__(self, code, data=None, headers=None):
        self.status_code, self.data, self.headers = code, data or {}, headers or {}
        self.ok = code < 400

    def json(self):
        return self.data


class Server:
    """Accepts bytes like a YouTube upload session and drops the connections listed in drops."""
    def __init__(self, size, drops=()):
        self.size, self.drops, self.got, self.calls, self.sessions = size, set(drops), b"", 0, 0

    def post(self, url, **kwargs):
        self.sessions += 1
        self.metadata = kwargs["json"]
        return Reply(200, headers={"Location": "https://www.googleapis.com/upload/session"})

    def put(self, url, data, headers, **kwargs):
        self.calls += 1
        if data:
            start = int(re.match(r"bytes (\d+)-", headers["Content-Range"])[1])
            assert start == len(self.got)
            if self.calls in self.drops:
                self.got += data[: len(data) // 2]
                raise requests.ConnectionError
            self.got += data
        if len(self.got) == self.size:
            return Reply(200, {"id": "video1", "status": {"privacyStatus": "public", "uploadStatus": "uploaded"}})
        return Reply(308, headers={"Range": f"bytes=0-{len(self.got) - 1}"} if self.got else {})


class YouTubeTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.run_dir = self.root / "episode"
        self.run_dir.mkdir()
        self.video = os.urandom(5000)
        (self.run_dir / "video.mp4").write_bytes(self.video)
        (self.run_dir / "text.txt").write_text("Description")
        (self.run_dir / "run.json").write_text(json.dumps({"title": "Čísla"}))
        for target, value in (("SUPPORT", self.root), ("CHUNK", 1000)):
            patcher = patch.object(youtube, target, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        for name, value in (("channel_check", lambda *_: {}), ("time.sleep", lambda _: None)):
            patcher = patch(f"youtube.{name}", value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def upload(self, server):
        args = argparse.Namespace(run=self.run_dir, title="T", visibility="public",
                                  description=self.run_dir / "text.txt")
        with patch.object(requests, "put", server.put), patch.object(requests, "post", server.post):
            youtube.upload(args, None, GFUNK)

    def test_resumes_after_drops_and_never_uploads_twice(self):
        server = Server(5000, drops=(2, 4, 7))
        self.upload(server)
        self.assertEqual(server.got, self.video)
        self.assertEqual(server.metadata["snippet"]["defaultLanguage"], "en")
        self.assertTrue(server.metadata["status"]["containsSyntheticMedia"])
        calls = server.calls
        self.upload(server)
        self.assertEqual((server.calls, server.sessions), (calls, 1))

    def test_gives_up_and_keeps_the_session(self):
        class Dead(Server):
            def put(self, *args, **kwargs):
                raise requests.ConnectionError
        dead = Dead(5000)
        with self.assertRaisesRegex(RuntimeError, "no progress"):
            self.upload(dead)
        server = Server(5000)
        self.upload(server)
        self.assertEqual((dead.sessions, server.sessions), (1, 0))

    def test_status_saves_the_live_video(self):
        self.upload(Server(5000))
        item = {"snippet": {"channelId": GFUNK.id}, "contentDetails": {"definition": "hd", "duration": "PT2M"},
                "status": {"uploadStatus": "processed", "privacyStatus": "public"}}
        image = self.run_dir / "thumb.jpg"
        image.write_bytes(b"x")
        args = argparse.Namespace(run=self.run_dir, wait=0, thumbnail=image)
        refused = Reply(403, {"error": {"errors": [{"reason": "forbidden"}]}})
        with patch.object(requests, "get", lambda *_, **__: Reply(200, {"items": [item]})), \
                patch.object(requests, "post", lambda *_, **__: refused):
            youtube.status(args, None, GFUNK)
            saved = json.loads((self.run_dir / "run.json").read_text())
            self.assertEqual(saved["title"], "Čísla")
            self.assertEqual((saved["youtube"]["id"], saved["youtube"]["upload_status"]), ("video1", "processed"))
            self.assertIn("forbidden", saved["youtube"]["custom_thumbnail"])
            item["status"]["privacyStatus"] = "private"
            with self.assertRaisesRegex(RuntimeError, "private"):
                youtube.status(args, None, GFUNK)

    def test_channels_keep_separate_receipts(self):
        folders = {youtube.receipt_folder(c, self.run_dir) for c in youtube.CHANNELS.values()}
        self.assertEqual(len(folders), 2)


if __name__ == "__main__":
    unittest.main()
