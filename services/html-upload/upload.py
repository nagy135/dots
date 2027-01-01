"""Create-only WSGI endpoint for single-file guest pages."""

import hmac
import json
import os
import secrets
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile

MAX_BYTES = 10 * 1024 * 1024
MAX_PAGES = 100
MAX_TOTAL = 250 * 1024 * 1024


def make_app(directory, password, expires, base_url):
    if not password or expires.tzinfo is None:
        raise ValueError("A password and timezone-aware deadline are required")

    def upload(environ, start_response):
        def reply(status, **data):
            start_response(status, [("Content-Type", "application/json"),
                                    ("Cache-Control", "no-store")])
            return [(json.dumps(data) + "\n").encode()]

        if environ["REQUEST_METHOD"] != "POST":
            return reply("405 Method Not Allowed", error="Use POST")
        if datetime.now(timezone.utc) >= expires:
            return reply("410 Gone", error="Uploads have closed")
        header = environ.get("HTTP_AUTHORIZATION", "").encode("latin-1")
        if not hmac.compare_digest(header, b"Bearer " + password):
            return reply("401 Unauthorized", error="Invalid or missing bearer password")
        if environ.get("CONTENT_TYPE", "").split(";")[0].strip().lower() != "text/html":
            return reply("415 Unsupported Media Type", error="Send text/html")
        try:
            length = int(environ.get("CONTENT_LENGTH") or "0")
        except ValueError:
            length = 0
        if length > MAX_BYTES:
            return reply("413 Content Too Large", error="Maximum size is 10 MiB")
        if length <= 0:
            return reply("400 Bad Request", error="Send a nonempty file with Content-Length")
        body = environ["wsgi.input"].read(length)
        try:
            html = body.decode("utf-8-sig")
        except UnicodeDecodeError:
            return reply("400 Bad Request", error="Expected UTF-8 HTML")
        if len(body) != length or "\0" in html or not html.lstrip().startswith("<"):
            return reply("400 Bad Request", error="Expected an HTML document")

        # A single synchronous worker serializes the quota check and publication.
        files = list(directory.glob("*.html"))
        if len(files) >= MAX_PAGES or sum(f.stat().st_size for f in files) + length > MAX_TOTAL:
            return reply("507 Insufficient Storage", error="Guest quota reached")

        name = secrets.token_hex(16) + ".html"
        with NamedTemporaryFile(dir=directory, prefix=".upload-") as staging:
            staging.write(body)
            staging.flush()
            os.fchmod(staging.fileno(), 0o644)
            os.link(staging.name, directory / name)
        return reply("201 Created", url=base_url + name)

    return upload


def from_systemd():
    return make_app(
        Path(os.environ["STATE_DIRECTORY"]),
        (Path(os.environ["CREDENTIALS_DIRECTORY"]) / "password").read_bytes().rstrip(b"\r\n"),
        datetime.fromisoformat(os.environ["UPLOAD_UNTIL"]),
        os.environ["PUBLIC_BASE_URL"],
    )
