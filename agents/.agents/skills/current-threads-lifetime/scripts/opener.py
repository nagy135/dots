#!/usr/bin/env python3
"""Open T3 Code threads for the inline graph, which cannot use t3code:// itself.

Listens on 127.0.0.1 only, needs the secret written into the page, opens nothing but
threads of the T3 Code environments it was started for, and quits after IDLE seconds without a click.
"""

import json
import os
import re
import secrets
import subprocess
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

STATE = Path.home() / ".cache/current-threads-lifetime/opener.json"
IDLE = 12 * 60 * 60
OPEN = "/usr/bin/open"
CODE = Path(__file__).stat().st_mtime_ns  # An updated skill starts a new opener. The old one times out.
SEGMENT = re.compile(r"[A-Za-z0-9_%.-]{1,600}")


def serve(environments):
    secret = secrets.token_urlsafe(24)
    deadline = time.monotonic() + IDLE

    class Handler(BaseHTTPRequestHandler):
        timeout = 5  # Drop connections that never send a request.

        def do_GET(self):
            nonlocal deadline
            given, _, rest = self.path.lstrip("/").partition("/")
            if not secrets.compare_digest(given.encode(), secret.encode()):
                return self.reply(403)
            deadline = time.monotonic() + IDLE
            if rest == "ping":
                return self.reply(204)
            place, _, thread = rest.partition("/")
            if place not in environments or not SEGMENT.fullmatch(thread):
                return self.reply(400)
            done = subprocess.run([OPEN, f"t3code://threads/{place}/{thread}"],
                                  stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL)
            self.reply(502 if done.returncode else 204)

        def reply(self, status):
            self.send_response(status)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Content-Length", "0")
            self.end_headers()

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    address = f"http://127.0.0.1:{server.server_port}/{secret}"
    STATE.parent.mkdir(parents=True, exist_ok=True)
    draft = STATE.with_suffix(f".{os.getpid()}")
    with os.fdopen(os.open(draft, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as out:
        json.dump(dict(address=address, environments=environments, pid=os.getpid(), code=CODE), out)
    draft.replace(STATE)
    print(address, flush=True)
    os.dup2(os.open(os.devnull, os.O_WRONLY), 1)  # Lets the parent stop reading.
    while (left := deadline - time.monotonic()) > 0:
        server.timeout = left
        server.handle_request()


def ensure(environments):
    """Return the address of a running opener, starting one if needed. None if unavailable."""
    environments = sorted(place for place in set(environments) if SEGMENT.fullmatch(place))
    if sys.platform != "darwin" or not environments:
        return None
    try:
        state = json.loads(STATE.read_text(encoding="utf-8"))
        if (state["environments"], state["code"]) == (environments, CODE):
            with urlopen(state["address"] + "/ping", timeout=1):
                return state["address"]
    except (OSError, URLError, ValueError, KeyError, TypeError):
        pass  # Not started yet, or it quit.
    try:
        child = subprocess.Popen([sys.executable, __file__, *environments], stdin=subprocess.DEVNULL,
                                 stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                 start_new_session=True, text=True)
        with child.stdout:
            return child.stdout.readline().strip() or None
    except OSError:
        return None


if __name__ == "__main__":
    serve(sys.argv[1:])
