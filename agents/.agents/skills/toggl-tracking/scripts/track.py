#!/usr/bin/env python3
"""Sensory daily review. Only export performs HTTP writes."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from render import render

ZONE = ZoneInfo("Europe/Bratislava")
WORKSPACE = 919680
ROOT = Path.home() / ".local/state/toggl-tracking"
ENDPOINT = f"workspaces/{WORKSPACE}/time_entries"


def check(ok, message):
    if not ok:
        raise ValueError(message)


def now():
    return datetime.now(ZONE).replace(microsecond=0)


def instant(value):
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    check(dt.tzinfo is not None, "Missing time zone")
    return dt.astimezone(ZONE)


def utc(dt):
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def seconds(a, b):
    return int(b.timestamp() - a.timestamp())


def read(path):
    return json.loads(path.read_text())


def encode(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2)


def save(path, obj):
    with path.open("x") as out:
        out.write(encode(obj) + "\n")


def thread():
    return os.environ.get("T3CODE_THREAD_ID") or os.environ.get("CODEX_THREAD_ID") or "local"


class Toggl:
    """Only the native executable handles credentials and HTTP."""
    binary = Path.home() / "Applications/Toggl Tracker.app/Contents/MacOS/toggl-tracker"

    def __init__(self):
        self.last = 0

    def run(self, *args, body=None):
        time.sleep(max(0, self.last + 1.1 - time.monotonic()))
        self.last = time.monotonic()
        result = subprocess.run([str(self.binary), *args], input=encode(body) if body else "",
                                text=True, capture_output=True)
        check(result.returncode == 0, (result.stderr or "").strip()[:400] or "Toggl Tracker failed")
        return json.loads(result.stdout)

    def __call__(self, path, method="GET", body=None, **query):
        if method == "GET" and path == "me/time_entries":
            return self.run("entries", "--from", query["start_date"], "--until", query["end_date"])
        if method == "GET" and path == "me/time_entries/current":
            return self.run("current")
        if method == "POST" and path == ENDPOINT:
            return self.run("create", "--apply", body=body)
        if method == "PUT" and path.startswith(ENDPOINT + "/"):
            ident = path.removeprefix(ENDPOINT + "/")
            check(ident.isdecimal(), "Invalid time entry ID")
            return self.run("update", ident, "--apply", body=dict(body, workspace_id=WORKSPACE))
        raise ValueError("Unsupported Toggl operation")


def collect(api, asof, history=False):
    midnight = asof.replace(hour=0, minute=0, second=0)
    start = midnight - timedelta(days=14 if history else 1)
    data = api("me/time_entries", start_date=utc(start),
               end_date=utc(midnight + timedelta(days=1)), meta="true")
    check(isinstance(data, list), "Incomplete Toggl response")
    running = api("me/time_entries/current", meta="true")
    if running and "data" in running:
        running = running["data"]
    if running:
        data = [x for x in data if x["id"] != running["id"]] + [running]
    targets, other, past = [], [], []
    for item in sorted(data, key=lambda x: instant(x["start"])):
        if item.get("server_deleted_at"):
            continue
        if item.get("stop") and instant(item["stop"]) <= midnight:
            if history and item["workspace_id"] == WORKSPACE:
                past.append({k: item.get(k) for k in (
                    "id", "description", "start", "duration", "client_name", "project_id", "project_name",
                    "task_id", "task_name", "billable", "project_active", "task_active")})
        elif instant(item["start"]) < midnight + timedelta(days=1):
            if item["workspace_id"] == WORKSPACE:
                targets.append(item)
            else:
                other.append({k: item.get(k) for k in ("id", "start", "stop")})
    return {"entries": targets, "busy": other}, past


def snapshot(api):
    start = now()
    data, past = collect(api, start, True)
    choices = api.run("tasks", "--workspace", str(WORKSPACE))
    catalog = {}
    for c in choices:
        if c.get("project_id") and c["workspace_id"] == WORKSPACE:
            key = str(c["project_id"]) + "/" + str(c.get("task_id") or 0)
            item = dict(project_id=c["project_id"], task_id=c.get("task_id"), project_name=c["project"],
                        task_name=c.get("task"), client_name=c.get("client"), billable=c["billable"])
            if not placeholder(item):
                catalog[key] = item
    asof = now()
    check(asof.date() == start.date(), "Date changed. Refresh snapshot.")
    ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix=f"{asof.date()}-", dir=ROOT))
    save(folder / "snapshot.json", dict(data, asof=asof.isoformat(), history=past, catalog=catalog, thread=thread()))
    print(folder)


def clock(day, text):
    return datetime.strptime(f"{day} {text}", "%Y-%m-%d %H:%M:%S").replace(tzinfo=ZONE)


def placeholder(entry):
    names = {str(entry.get(k) or "").strip().casefold()
             for k in ("project_name", "client_name", "task_name")}
    return ("z_unknown" in names or entry.get("project_id") == 187730900
            or entry.get("task_id") == 86934475)


def compile_review(snap, draft, full, replace=()):
    asof = instant(snap["asof"])
    day = asof.date()
    midnight = asof.replace(hour=0, minute=0, second=0)
    sources = {i["id"]: i for i in snap["entries"]}
    examples = {i["id"]: i for i in snap["history"] + snap["entries"]}
    examples.update(snap.get("catalog", {}))
    rows, operations, ignored = [], [], []
    notes = list(draft.get("notes", []))
    groups = {}
    check(set(draft) <= {"rows", "waiting", "next", "notes"}, "Unexpected draft keys")
    for item in draft.get("rows", []):
        src = item["source"]
        check(src == "missed" or src in sources, "Unknown source")
        groups.setdefault(src, []).append(item)
    check(set(groups) - {"missed"} == set(replace),
          "Existing records are protected. Only use --replace for specific user-requested edits.")

    def add(a, b, values, kind, evidence=""):
        rows.append(dict(start=a.isoformat(), end=b.isoformat(), seconds=seconds(a, b),
                         description=values.get("description") or "Untitled",
                         project=values.get("project_name") or "No project",
                         task=values.get("task_name"), billable=values.get("billable"),
                         kind=kind, evidence=evidence))

    for src, entry in sources.items():
        check(entry["workspace_id"] == WORKSPACE, "Workspace mismatch")
        if src in groups:
            continue
        if placeholder(entry):
            ignored.append(entry)
            continue
        a = max(midnight, instant(entry["start"]))
        b = instant(entry["stop"]) if entry.get("stop") else asof
        check(b <= asof and a <= b, "Existing entry reaches into the future. Review manually.")
        add(a, b, entry, "Saved" if entry.get("stop") else "Running")

    for src, parts in groups.items():
        original = sources.get(src)
        if original:
            check(original.get("stop") and instant(original["start"]) >= midnight,
                  "Keep running and overnight entries intact")
            check(not original.get("locked") and not original.get("locked_at"), "Locked entry")
            cursor = instant(original["start"])
        for idx, part in enumerate(parts):
            a, b = clock(day, part["start"]), clock(day, part["end"])
            check(a < b <= asof and seconds(a, b) > 0, "Review must cover elapsed time only")
            if original:
                check(a == cursor, "Split must cover the original timer exactly")
                cursor = b
            example = examples.get(part["like"])
            check(example and not placeholder(example) and example.get("project_id") and example.get("project_active") is not False
                  and (not example.get("task_id") or example.get("task_active") is not False)
                  and type(example.get("billable")) is bool, "Use an active, verified Toggl example")
            desc = part["description"].strip()
            why = part["evidence"].strip()
            check(desc and why, "Include a description and supporting activity")
            if not original and any(instant(x["start"]) < b and
                                    (not x.get("stop") or instant(x["stop"]) > a) for x in ignored):
                notes.append(f"Review only · {part['start']} – {part['end']} · {desc}. "
                             "Overlaps a placeholder. Excluded from totals and export.")
                continue
            payload = dict(description=desc, project_id=example["project_id"], task_id=example.get("task_id"),
                           billable=example["billable"], start=utc(a), stop=utc(b), duration=seconds(a, b))
            update = bool(original and idx == 0)
            if not update:
                payload.update(workspace_id=WORKSPACE, created_with="SensoryTimeReview")
                if original and original.get("tags"):
                    payload["tags"] = original["tags"]
            operations.append({"id": src if update else None, "body": payload})
            kind = ("Split" if len(parts) > 1 else "Edit") if original else "Missed"
            add(a, b, dict(example, description=desc), kind, why)
        if original:
            check(cursor == instant(original["stop"]), "Split must end at the original stop")

    if ignored:
        notes.append(f"Z_Unknown placeholders excluded and left untouched ({len(ignored)}).")
    if replace:
        notes.append("Requested changes to existing entries · " + ", ".join(map(str, replace)))
    rows.sort(key=lambda r: r["start"])
    covered_until = midnight
    for row in rows:
        a, b = instant(row["start"]), instant(row["end"])
        if row["kind"] in ("Split", "Edit", "Missed"):
            check(not any(other is not row and instant(other["start"]) < b
                          and instant(other["end"]) > a for other in rows),
                  "Overlapping time entries")
            for other in snap["busy"]:
                check((other["stop"] and instant(other["stop"]) <= a) or instant(other["start"]) >= b,
                      "Conflicting time in another workspace")
        elif a < covered_until:
            notes.append("Existing Toggl records overlap. Total includes both recorded durations.")
        covered_until = max(covered_until, b)
    elapsed = sum(r["seconds"] for r in rows)
    remaining = max(0, 8 * 3600 - elapsed)
    if full:
        cursor = asof
        for idea in draft.get("next", []):
            if not remaining:
                break
            a = max(cursor, clock(day, idea["start"])) if "start" in idea else cursor
            size = min(int(idea["minutes"]) * 60, remaining, seconds(a, midnight + timedelta(days=1)) - 1)
            if size <= 0:
                break
            cursor = datetime.fromtimestamp(a.timestamp() + size, ZONE)
            add(a, cursor, {"description": idea["description"], "project_name": idea["project"],
                            "task_name": idea.get("task")}, "Planned", idea.get("reason", ""))
            remaining -= size
    return dict(rows=rows, operations=operations, waiting=draft.get("waiting", []),
                notes=notes, asof=snap["asof"], full=full, remaining=remaining)


def review(folder, full, replace):
    snap, draft = read(folder / "snapshot.json"), read(folder / "draft.json")
    check(snap["thread"] == thread(), "Wrong thread")
    plan = compile_review(snap, draft, full, replace)
    key = hashlib.sha256(encode([snap, plan]).encode()).hexdigest()[:16]
    return key, plan, snap


def latest_path():
    name = hashlib.sha256(thread().encode()).hexdigest()[:24]
    return ROOT / f"latest-{name}.json"


def preview(folder, full, replace=()):
    with (ROOT / "export.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        key, plan, _ = review(folder, full, replace)
        page = folder / f"{key}.html"
        page.write_text(render(plan))
        latest = dict(folder=str(folder.resolve()), key=key, full=full, replace=replace)
        latest_path().write_text(encode(latest))
    print(encode(dict(path=str(page), review=key, writes=len(plan["operations"]))))


def fingerprint(items):
    fields = ("workspace_id", "user_id", "at", "start", "stop", "description", "duration",
              "project_id", "task_id", "tags", "billable", "locked", "locked_at")
    return {i["id"]: [i.get(k) for k in fields] for i in items}


def matches(item, body):
    for k, v in body.items():
        if k == "created_with":
            continue
        if k in ("start", "stop"):
            if not item.get(k) or instant(item[k]) != instant(v):
                return False
        elif item.get(k) != v:
            return False
    return True


def export(api, folder, approved):
    with (ROOT / "export.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        latest = read(latest_path())
        check(str(folder.resolve()) == latest["folder"], "Superseded preview. Use latest review.")
        key, plan, snap = review(folder, latest["full"], latest["replace"])
        check(approved == key == latest["key"] and (folder / f"{key}.html").read_text() == render(plan),
              "Draft changed. Render and obtain fresh approval.")
        check(instant(snap["asof"]).date() == now().date(), "Different day. Refresh.")
        if not plan["operations"]:
            print("No changes to export.")
            return
        check(not (folder / "backup.json").exists(), "Already attempted. Inspect receipt and refresh.")
        before, _ = collect(api, now())
        check(fingerprint(before["entries"]) == fingerprint(snap["entries"]) and before["busy"] == snap["busy"],
              "Toggl changed. Refresh preview and obtain new approval.")
        save(folder / "backup.json", before["entries"])
        expected = {}
        original = fingerprint(before["entries"])
        with (folder / "journal.jsonl").open("x") as journal:
            for op in plan["operations"]:
                check(now().date() == instant(snap["asof"]).date() and instant(op["body"]["stop"]) <= now(),
                      "Date or clock changed. Reconcile.")
                ident, body = op["id"], op["body"]
                print(json.dumps({"attempt": op}), file=journal, flush=True)
                result = api(f"{ENDPOINT}/{ident}", "PUT", body) if ident else api(ENDPOINT, "POST", body)
                rid = result["id"]
                print(json.dumps({"response_id": rid}), file=journal, flush=True)
                check((rid == ident if ident else rid not in original) and rid not in expected
                      and matches(result, body), "Write mismatch. Reconcile before continuing.")
                expected[rid] = body
        after, _ = collect(api, now())
        actual = {i["id"]: i for i in after["entries"]}
        check(set(actual) == set(original) | set(expected) and
              all(matches(actual[k], v) for k, v in expected.items()) and
              all(fingerprint([actual[k]])[k] == v for k, v in original.items() if k not in expected),
              "Verification mismatch. Inspect journal and live entries.")
        save(folder / "receipt.json", after["entries"])
        print(encode(dict(verified_ids=list(expected), backup=str(folder / "backup.json"))))


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("snapshot")
    show = commands.add_parser("preview")
    push = commands.add_parser("export")
    for sub in (show, push):
        sub.add_argument("folder", type=Path)
    show.add_argument("--full-day", action="store_true")
    show.add_argument("--replace", action="append", type=int, default=[], metavar="ENTRY_ID")
    push.add_argument("--approved", required=True)
    args = parser.parse_args()
    if args.action == "preview":
        preview(args.folder, args.full_day, args.replace)
    elif args.action == "snapshot":
        snapshot(Toggl())
    else:
        export(Toggl(), args.folder, args.approved)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, TypeError, OSError) as exc:
        raise SystemExit(f"Stopped: {exc}. Check for a backup and reconcile any attempted writes before retrying.")
