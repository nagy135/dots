"""YouTube API setup, resumable upload and verification for Rapové Novinky and G-Funk News."""
import argparse
import datetime
import fcntl
import hashlib
import json
import os
import re
import sys
import tempfile
import time
import webbrowser
from pathlib import Path
from typing import NamedTuple
from urllib.parse import urlsplit

import requests
from google.auth.exceptions import RefreshError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from keyring.backends.macOS import Keyring


class Channel(NamedTuple):
    id: str
    service: str
    folder: str
    snippet: dict
    status: dict


CHANNELS = {
    "rapove-novinky": Channel("UCMRc1toI89knx7W_7IXU_Tg", "slovak-politics-rap.youtube", "Rapove Novinky",
                              {"defaultLanguage": "sk"}, {}),
    "g-funk-news": Channel("UCdxDO25UJ-vq33T0KcYuANg", "g-funk-news.youtube", "G-Funk News",
                           {"defaultLanguage": "en", "defaultAudioLanguage": "en"},
                           {"selfDeclaredMadeForKids": False}),
}
PROJECT = "rapove-novinky-uploads"
SCOPES = ["https://www.googleapis.com/auth/youtube." + s for s in ("readonly", "upload")]
SUPPORT = Path.home() / "Library/Application Support"
API = "https://www.googleapis.com/youtube/v3/"
INSERT = "https://www.googleapis.com/upload/youtube/v3/videos"
THUMBNAIL = "https://www.googleapis.com/upload/youtube/v3/thumbnails/set"
CHUNK = 2 * 1024 * 1024
MAX_STALLS = 10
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


def channel_check(credentials, channel):
    if not credentials.valid:
        credentials.refresh(Request())
    headers = {"Authorization": "Bearer " + credentials.token}
    result = check(requests.get(API + "channels", headers=headers, timeout=30,
                                params={"part": "id,snippet", "mine": "true"}))
    items = result.get("items", [])
    if [v["id"] for v in items] != [channel.id]:
        raise RuntimeError("The authorized YouTube channel does not match " + channel.id)
    print(f'{items[0]["snippet"]["title"]} ({channel.id})', flush=True)
    return headers


def load_client(channel):
    """Every channel shares one desktop client, so any saved grant can supply it."""
    for known in (channel, *CHANNELS.values()):
        stored = KEYCHAIN.get_password(known.service, known.id)
        if stored:
            return json.loads(stored)
    raise ValueError("First setup requires the downloaded desktop client JSON")


def setup(channel, client_file):
    if client_file:
        client = json.loads(client_file.read_bytes())
    else:
        saved = load_client(channel)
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
    channel_check(credentials, channel)
    data = json.loads(credentials.to_json())
    data.pop("token", None)
    data.pop("expiry", None)
    KEYCHAIN.set_password(channel.service, channel.id, json.dumps(data))
    print("Offline credential saved in macOS Keychain.")


def save(path, data, indent=None):
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, encoding="utf-8", delete=False) as tmp:
        json.dump(data, tmp, ensure_ascii=False, indent=indent)
        tmp.flush()
        os.fsync(tmp.fileno())
    os.replace(tmp.name, path)


def report_upload(result, requested_visibility):
    print(json.dumps(result, ensure_ascii=False))
    if result["visibility"] != requested_visibility:
        raise RuntimeError(f"YouTube saved the video as {result['visibility']}; "
                           f"requested {requested_visibility}. Keep the existing video ID.")


def receipt_folder(channel, run):
    return SUPPORT / channel.folder / "uploads" / hashlib.sha256(os.fsencode(run)).hexdigest()


def digest_of(video):
    with video.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def send(url, video, size, headers):
    """Send the file in chunks. After a dropped connection, continue from the bytes YouTube has."""
    def put(data, byte_range):
        return requests.put(url, data=data, timeout=60, allow_redirects=False,
                            headers={**headers, "Content-Range": byte_range, "Content-Type": "video/mp4"})

    best, stalls, response = -1, 0, None
    with video.open("rb") as stream:
        while stalls <= MAX_STALLS:
            try:
                if response is None:
                    response = put(b"", f"bytes */{size}")
                if response.status_code == 308:
                    match = re.fullmatch(r"bytes=0-(\d+)", response.headers.get("Range", ""))
                    start = int(match[1]) + 1 if match else 0
                    if start > best:
                        best, stalls = start, 0
                        print(f"{start / size:.0%} uploaded", file=sys.stderr, flush=True)
                    else:
                        stalls += 1
                    stream.seek(start)
                    chunk = stream.read(CHUNK)
                    if not chunk:
                        raise RuntimeError("Session has all bytes but no final receipt; reconcile before retry")
                    response = put(chunk, f"bytes {start}-{start + len(chunk) - 1}/{size}")
                    continue
                if response.status_code < 500:
                    return response
            except (requests.ConnectionError, requests.Timeout) as exc:
                print(f"{type(exc).__name__}, resuming", file=sys.stderr, flush=True)
            stalls += 1
            response = None
            time.sleep(min(2 ** stalls, 20))
    raise RuntimeError("YouTube reported no progress; retry this run")


def upload(args, credentials, channel):
    run = args.run.resolve(strict=True)
    video = run / "video.mp4"
    size = video.stat().st_size
    description = args.description.read_text().strip()
    if not (size and 0 < len(args.title) <= 100 and 0 < len(description.encode()) <= 5000):
        raise ValueError("Check video size, title and description limits")
    digest = digest_of(video)
    metadata = {"snippet": {"title": args.title, "description": description,
                            "categoryId": "10", **channel.snippet},
                "status": {"privacyStatus": args.visibility, "containsSyntheticMedia": True, **channel.status}}
    directory = receipt_folder(channel, run)
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    path = directory / "state.json"
    with (directory / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        headers = channel_check(credentials, channel)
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
        response = send(url, video, size, headers)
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


def set_thumbnail(headers, video_id, image):
    kind = "image/png" if image.suffix.lower() == ".png" else "image/jpeg"
    response = requests.post(THUMBNAIL, headers={**headers, "Content-Type": kind},
                             params={"videoId": video_id, "uploadType": "media"},
                             data=image.read_bytes(), timeout=60)
    if response.ok:
        return "set"
    try:
        check(response)
    except RuntimeError as exc:
        return "refused: " + str(exc)


def status(args, credentials, channel):
    """Wait for processing, check the live video and save it as youtube in run.json."""
    run = args.run.resolve(strict=True)
    record = json.loads((receipt_folder(channel, run) / "state.json").read_bytes())
    if "result" not in record:
        raise RuntimeError("The upload has not finished; repeat the upload command")
    if record["sha256"] != digest_of(run / "video.mp4"):
        raise ValueError("video.mp4 changed after the upload")
    video_id = record["result"]["id"]
    headers = channel_check(credentials, channel)
    deadline = time.monotonic() + args.wait
    while True:
        items = check(requests.get(API + "videos", headers=headers, timeout=30, params={
            "id": video_id, "part": "snippet,status,contentDetails"})).get("items", [])
        state = items[0]["status"]["uploadStatus"] if items else "missing"
        if state not in ("uploaded", "missing") or time.monotonic() > deadline:
            break
        time.sleep(10)
    if not items:
        raise RuntimeError(f"YouTube has no record of {video_id} yet; check again before uploading anything")
    item = items[0]
    if item["snippet"]["channelId"] != channel.id:
        raise RuntimeError("The video is on a different channel")
    run_file = run / "run.json"
    info = json.loads(run_file.read_text(encoding="utf-8"))
    saved = info.get("youtube") or {}
    if saved.get("id", video_id) != video_id:
        raise ValueError("run.json already names a different video")
    saved.update(id=video_id, url="https://youtu.be/" + video_id, channel_id=channel.id,
                 visibility=item["status"]["privacyStatus"], upload_status=state,
                 hd=item["contentDetails"]["definition"], duration=item["contentDetails"]["duration"],
                 synthetic_requested=True,
                 checked_at=datetime.datetime.now().astimezone().isoformat(timespec="seconds"))
    if args.thumbnail:
        saved["custom_thumbnail"] = set_thumbnail(headers, video_id, args.thumbnail)
    info["youtube"] = saved
    save(run_file, info, indent=2)
    print(json.dumps(saved, ensure_ascii=False, indent=2))
    if (state, saved["visibility"]) != ("processed", "public"):
        raise RuntimeError(f"Not finished: the video is {saved['visibility']} and {state}")


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--channel", choices=CHANNELS, default="rapove-novinky")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("setup").add_argument("client_file", type=Path, nargs="?")
    commands.add_parser("verify")
    send = commands.add_parser("upload")
    send.add_argument("run", type=Path)
    send.add_argument("--title", required=True)
    send.add_argument("--description", type=Path, required=True)
    send.add_argument("--visibility", choices=("private", "unlisted", "public"), default="public")
    live = commands.add_parser("status")
    live.add_argument("run", type=Path)
    live.add_argument("--wait", type=int, default=90, help="seconds to wait for processing")
    live.add_argument("--thumbnail", type=Path)
    args = parser.parse_args()
    channel = CHANNELS[args.channel]
    if args.command == "setup":
        setup(channel, args.client_file)
        return
    secret = KEYCHAIN.get_password(channel.service, channel.id)
    if not secret:
        raise RuntimeError("Run setup with the project desktop client first")
    credentials = Credentials.from_authorized_user_info(json.loads(secret), SCOPES)
    if args.command == "verify":
        channel_check(credentials, channel)
    elif args.command == "status":
        status(args, credentials, channel)
    else:
        upload(args, credentials, channel)


if __name__ == "__main__":
    try:
        main()
    except RefreshError:
        sys.exit("Google declined the token refresh; reconnect with setup")
    except requests.RequestException as exc:
        sys.exit(f"Network error ({type(exc).__name__}); retry the same operation")
    except (OSError, ValueError, RuntimeError) as exc:
        sys.exit(str(exc))
