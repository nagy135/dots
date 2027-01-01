import io
import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import upload


class UploadTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.app = self.create_app(2099)

    def create_app(self, year):
        return upload.make_app(self.directory, b"test", datetime(year, 1, 1, tzinfo=timezone.utc),
                               "https://example.org/guest/")

    def request(self, body=b"<!doctype html><title>Hello</title>", **changes):
        env = dict(REQUEST_METHOD="POST", HTTP_AUTHORIZATION="Bearer test",
                   CONTENT_TYPE="text/html", CONTENT_LENGTH=str(len(body)))
        env["wsgi.input"] = io.BytesIO(body)
        status = []
        response = self.app(env | changes, lambda code, headers: status.append(code))
        return int(status[0][:3]), json.loads(b"".join(response))

    def test_create_only(self):
        body = b"<html>hello</html>"
        code, data = self.request(body)
        self.assertEqual(code, 201)
        name = data["url"].split("/")[-1]
        self.assertRegex(name, r"^[0-9a-f]{32}\.html$")
        self.assertEqual(self.request()[0], 201)
        self.assertEqual((self.directory / name).read_bytes(), body)
        self.assertEqual(len(list(self.directory.iterdir())), 2)

    def test_rejections_write_nothing(self):
        for args, code in [
            (dict(REQUEST_METHOD="PUT"), 405), (dict(HTTP_AUTHORIZATION=""), 401),
            (dict(HTTP_AUTHORIZATION="Bearer wrong"), 401), (dict(CONTENT_TYPE="image/png"), 415),
            (dict(CONTENT_LENGTH=str(upload.MAX_BYTES + 1)), 413),
            (dict(body=b""), 400), (dict(body=b"plain text"), 400),
            (dict(body=b"<html>\xff"), 400), (dict(CONTENT_LENGTH="100"), 400),
        ]:
            with self.subTest(args=args):
                self.assertEqual(self.request(**args)[0], code)
        self.app = self.create_app(2000)
        self.assertEqual(self.request()[0], 410)
        self.assertEqual(list(self.directory.iterdir()), [])

    def test_quota(self):
        self.assertEqual(self.request()[0], 201)
        with patch.object(upload, "MAX_PAGES", 1):
            self.assertEqual(self.request()[0], 507)
        with patch.object(upload, "MAX_TOTAL", 40):
            self.assertEqual(self.request()[0], 507)
        self.assertEqual(len(list(self.directory.iterdir())), 1)
