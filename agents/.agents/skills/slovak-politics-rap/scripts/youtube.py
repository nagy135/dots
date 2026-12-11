"""Rapové Novinky API setup, read-only verification and resumable upload."""
import argparse
import fcntl
import hashlib
import json
import os
import re
import sys
import tempfile
import webbrowser
from pathlib import Path
from urllib.parse import urlsplit

import requests
from google.auth.exceptions import RefreshError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from keyring.backends.macOS import Keyring

CHANNEL = "UCMRc1toI89knx7W_7IXU_Tg"
PROJECT = "rapove-novinky-uploads"
SERVICE = "slovak-politics-rap.youtube"
SCOPES = ["https://www.googleapis.com/auth/youtube." + s for s in ("readonly", "upload")]
ROOT = Path.home() / "Library/Application Support/Rapove Novinky"
API = "https://www.googleapis.com/youtube/v3/"
INSERT = "https://www.googleapis.com/upload/youtube/v3/videos"
KEYCHAIN = Keyring()


def check(response):
    if not response.ok:
        try:
            error = response.json()["error"]
            reason = error["errors"][0]["reason"]
        except (ValueError, KeyError, TypeError, IndexError):
            reason = "request failed"
        raise RuntimeError(f"YouTube returned HTTP {response.status_code} ({reason})")
    return response.json()


def channel_check(credentials):
    if not credentials.valid:
        credentials.refresh(Request())
    headers = {"Authorization": "Bearer " + credentials.token}
    result = check(requests.get(API + "channels", headers=headers, timeout=30,
                                params={"part": "id,snippet", "mine": "true"}))
    items = result.get("items", [])
    if [v["id"] for v in items] != [CHANNEL]:
        raise RuntimeError("The authorized YouTube channel does not match " + CHANNEL)
    print(f'{items[0]["snippet"]["title"]} ({CHANNEL})', flush=True)
    return headers


def setup(client_file):
    if client_file:
        client = json.loads(client_file.read_bytes())
    else:
        stored = KEYCHAIN.get_password(SERVICE, CHANNEL)
        if not stored:
            raise ValueError("First setup requires the downloaded desktop client JSON")
        saved = json.loads(stored)
        client = {"installed": {"project_id": PROJECT, "client_id": saved["client_id"],
                                "client_secret": saved["client_secret"], "token_uri": saved["token_uri"],
                                "auth_uri": "https://accounts.google.com/o/oauth2/auth"}}
    if client["installed"]["project_id"] != PROJECT:
        raise ValueError("Desktop client belongs to a different project")
    # Use the provider's installed-app flow, loopback callback, state and PKCE.
    flow = InstalledAppFlow.from_client_config(client, scopes=SCOPES, autogenerate_code_verifier=True)
    class Opera(webbrowser.BaseBrowser):
        def open(self, url, new=0, autoraise=True):
            import subprocess
            subprocess.run(["/usr/bin/open", "-a", "Opera", url], check=True)
            return True
    webbrowser.register("rapove-opera", None, Opera())
    credentials = flow.run_local_server(host="127.0.0.1", port=0, browser="rapove-opera",
                                        authorization_prompt_message=None, prompt="consent",
                                        success_message="Consent received. You can close this tab.",
                                        timeout_seconds=600)
    if not credentials.refresh_token:
        raise ValueError("Google did not issue offline access")
    if credentials.granted_scopes and not set(SCOPES).issubset(credentials.granted_scopes):
        raise ValueError("Both YouTube permissions are required")
    channel_check(credentials)
    data = json.loads(credentials.to_json())
    data.pop("token", None)
    data.pop("expiry", None)
    KEYCHAIN.set_password(SERVICE, CHANNEL, json.dumps(data))
    print("Offline credential saved in macOS Keychain.")


def save(path, data):
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as tmp:
        json.dump(data, tmp)
        tmp.flush()
        os.fsync(tmp.fileno())
    os.replace(tmp.name, path)


def report_upload(result, requested_visibility):
    print(json.dumps(result, ensure_ascii=False))
    if result["visibility"] != requested_visibility:
        raise RuntimeError(f"YouTube saved the video as {result['visibility']}; "
                           f"requested {requested_visibility}. Keep the existing video ID.")


def upload(args, credentials):
    run = args.run.resolve(strict=True)
    video = run / "video.mp4"
    size = video.stat().st_size
    description = args.description.read_text().strip()
    if not (size and 0 < len(args.title) <= 100 and 0 < len(description.encode()) <= 5000):
        raise ValueError("Check video size, title and description limits")
    with video.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    metadata = {"snippet": {"title": args.title, "description": description,
                            "categoryId": "10", "defaultLanguage": "sk"},
                "status": {"privacyStatus": args.visibility, "containsSyntheticMedia": True}}
    directory = ROOT / "uploads" / hashlib.sha256(os.fsencode(run)).hexdigest()
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    path = directory / "state.json"
    with (directory / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        headers = channel_check(credentials)
        if path.exists():
            record = json.loads(path.read_bytes())
            if record["sha256"] != digest or record["metadata"] != metadata:
                raise ValueError("Existing upload in this run has different media or metadata")
            if "result" in record:
                report_upload(record["result"], args.visibility)
                return
        else:
            response = requests.post(INSERT, params={"uploadType": "resumable", "part": "snippet,status"},
                                     headers={**headers, "X-Upload-Content-Type": "video/mp4",
                                              "X-Upload-Content-Length": str(size)}, json=metadata,
                                     allow_redirects=False, timeout=60)
            if response.status_code != 200:
                check(response)
                raise RuntimeError("No upload session returned")
            record = {"sha256": digest, "metadata": metadata, "session": response.headers["Location"]}
            save(path, record)
        url = record["session"]
        dest = urlsplit(url)
        if dest.scheme != "https" or dest.hostname not in {"www.googleapis.com", "youtube.googleapis.com"}:
            raise ValueError("Unexpected YouTube upload session host")
        def put(data, byte_range):
            return requests.put(url, data=data, timeout=180, allow_redirects=False,
                                headers={**headers, "Content-Range": byte_range, "Content-Type": "video/mp4"})
        response = put(b"", f"bytes */{size}")
        with video.open("rb") as stream:
            previous_start = -1
            while response.status_code == 308:
                match = re.fullmatch(r"bytes=0-(\d+)", response.headers.get("Range", ""))
                start = int(match[1]) + 1 if match else 0
                if start <= previous_start:
                    raise RuntimeError("YouTube reported no progress; retry this run")
                previous_start = start
                stream.seek(start)
                chunk = stream.read(8 * 1024 * 1024)
                if not chunk:
                    raise RuntimeError("Session has all bytes but no final receipt; reconcile before retry")
                response = put(chunk, f"bytes {start}-{start + len(chunk) - 1}/{size}")
        if response.status_code not in (200, 201):
            check(response)
            raise RuntimeError("Upload outcome uncertain; retry the same run")
        item = response.json()
        result = {"url": "https://youtu.be/" + item["id"], "id": item["id"],
                  "visibility": item["status"]["privacyStatus"], "status": item["status"]["uploadStatus"]}
        record.pop("session")
        record["result"] = result
        save(path, record)
        report_upload(result, args.visibility)


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("setup").add_argument("client_file", type=Path, nargs="?")
    commands.add_parser("verify")
    send = commands.add_parser("upload")
    send.add_argument("run", type=Path)
    send.add_argument("--title", required=True)
    send.add_argument("--description", type=Path, required=True)
    send.add_argument("--visibility", choices=("private", "unlisted", "public"), default="public")
    args = parser.parse_args()
    if args.command == "setup":
        setup(args.client_file)
        return
    secret = KEYCHAIN.get_password(SERVICE, CHANNEL)
    if not secret:
        raise RuntimeError("Run setup with the project desktop client first")
    credentials = Credentials.from_authorized_user_info(json.loads(secret), SCOPES)
    if args.command == "verify":
        channel_check(credentials)
    else:
        upload(args, credentials)


if __name__ == "__main__":
    try:
        main()
    except RefreshError:
        sys.exit("Google declined the token refresh; reconnect with setup")
    except requests.RequestException as exc:
        sys.exit(f"Network error ({type(exc).__name__}); retry the same operation")
    except (OSError, ValueError, RuntimeError) as exc:
        sys.exit(str(exc))
