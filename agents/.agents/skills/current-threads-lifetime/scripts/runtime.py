#!/usr/bin/env python3
"""Draw the Claude Code threads running on this machine as a self-contained HTML graph."""

import argparse
import json
import os
import re
import sqlite3
import subprocess
import tempfile
import time
from contextlib import closing
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

import opener

SESSIONS = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "sessions"
DEFAULT_DB = Path.home() / ".t3/userdata/statev2.sqlite"
TEMPLATE = Path(__file__).resolve().parents[1] / "assets/graph.html"
STYLES = ["lanes", "branches", "burst", "staircase", "ticks", "history"]
DEFAULT_STYLES = ["lanes", "burst", "history"]
GROUPS = ["working", "active", "snoozed"]
LSTART = "%a %b %d %H:%M:%S %Y"


def live_starts(pids):
    """Map live PIDs to their start time in the UTC format Claude Code records."""
    if not pids:
        return {}
    out = subprocess.run(["ps", "-o", "pid=,lstart=", "-p", ",".join(map(str, pids))],
                         capture_output=True, text=True,
                         env={**os.environ, "TZ": "UTC", "LC_ALL": "C"}).stdout
    rows = (line.split(None, 1) for line in out.splitlines() if line.strip())
    return {int(pid): " ".join(start.split()) for pid, start in rows}


def same_process(recorded, actual):
    """A reused PID has a different start. Other platforms may record another format."""
    try:
        gap = datetime.strptime(" ".join(recorded.split()), LSTART) - datetime.strptime(actual, LSTART)
    except (AttributeError, ValueError):
        return True
    return abs(gap.total_seconds()) <= 2


def sessions(folder):
    found = []
    for file in folder.glob("*.json"):
        try:
            record = json.loads(file.read_text(encoding="utf-8"))
            record["pid"], record["sessionId"], record["startedAt"]
        except (OSError, ValueError, KeyError, TypeError):
            continue  # Removed or rewritten while we read the folder.
        found.append(record)
    alive = live_starts([s["pid"] for s in found])
    return [s for s in found
            if s["pid"] in alive and same_process(s.get("procStart"), alive[s["pid"]])]


NO_WAKE_YEAR = "9999"  # T3 Code stores a snooze without a wake time this way.


def millis(iso):
    return int(datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp() * 1000) if iso else None


def t3_threads(path, ids):
    """Titles, projects, parents and turn starts for sessions T3 Code launched."""
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("BEGIN")
        marks = ",".join("?" * len(ids))
        linked = db.execute(f"""
            SELECT json_extract(payload_json, '$.nativeThreadRef.nativeId'), thread_id
            FROM orchestration_v2_projection_provider_threads
            WHERE json_extract(payload_json, '$.nativeThreadRef.nativeId') IN ({marks})
              AND thread_id IS NOT NULL ORDER BY updated_at
        """, ids).fetchall()
        threads = {}
        pending = [thread for _, thread in linked]
        while pending:
            thread = pending.pop()
            if thread in threads:
                continue
            row = db.execute("""
                SELECT t.title, p.title,
                       CASE json_extract(t.payload_json, '$.lineage.relationshipToParent')
                         WHEN 'subagent' THEN json_extract(t.payload_json, '$.lineage.parentThreadId') END,
                       (SELECT json_extract(r.payload_json, '$.startedAt')
                        FROM orchestration_v2_projection_runs r
                        WHERE r.thread_id = t.thread_id AND r.status IN ('running', 'waiting')
                        ORDER BY r.ordinal DESC LIMIT 1)
                FROM orchestration_v2_projection_threads t
                LEFT JOIN projection_projects p ON p.project_id = t.project_id
                WHERE t.thread_id = ?
            """, (thread,)).fetchone()
            if row:
                threads[thread] = dict(title=row[0], project=row[1], parent=row[2], since=millis(row[3]))
                if row[2]:
                    pending.append(row[2])
        return dict(linked), threads


def thread_link(path, thread):
    """Path shared by t3code://threads/ and https://app.t3.codes/threads/."""
    try:
        environment = (path.parent / "environment-id").read_text(encoding="utf-8").strip()
    except OSError:
        return None
    return f"{quote(environment, safe='')}/{quote(thread, safe='')}" if environment else None


def open_threads(path, extra):
    """Every unsettled Claude thread, plus the running ones, with all recorded runs.

    Parents of side chats and subagents come along too, even when they are settled.
    """
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("BEGIN")

        def read(where, values):
            return db.execute(f"""
                SELECT t.thread_id, t.title, p.title, t.created_at, t.archived_at,
                       json_extract(t.payload_json, '$.settledOverride') IS 'settled',
                       json_extract(t.payload_json, '$.settledAt'),
                       json_extract(t.payload_json, '$.snoozedAt'),
                       json_extract(t.payload_json, '$.snoozedUntil'),
                       CASE WHEN json_extract(t.payload_json, '$.lineage.sideChat') THEN 'side chat'
                            WHEN json_extract(t.payload_json, '$.lineage.relationshipToParent') = 'subagent'
                            THEN 'subagent' END,
                       json_extract(t.payload_json, '$.lineage.parentThreadId')
                FROM orchestration_v2_projection_threads t
                LEFT JOIN projection_projects p ON p.project_id = t.project_id
                WHERE t.deleted_at IS NULL AND ({where})
            """, values).fetchall()

        found, asked = {}, set()
        rows = read(f"""t.thread_id IN ({",".join("?" * len(extra))}) OR (
            t.default_provider = 'claudeAgent' AND t.archived_at IS NULL
            AND json_extract(t.payload_json, '$.settledOverride') IS NOT 'settled'
            AND json_extract(t.payload_json, '$.lineage.relationshipToParent') IS NOT 'subagent')""", extra)
        while rows:
            for (thread, title, project, created, archived, settled, settled_at, snoozed, wakes,
                 kind, parent) in rows:
                runs = db.execute("""
                    SELECT json_extract(payload_json, '$.startedAt'), completed_at
                    FROM orchestration_v2_projection_runs
                    WHERE thread_id = ? AND json_extract(payload_json, '$.startedAt') IS NOT NULL
                    ORDER BY ordinal
                """, (thread,)).fetchall()
                found[thread] = dict(
                    title=title, project=project, created=millis(created),
                    settled=millis(settled_at if settled else archived) if settled or archived else None,
                    snooze=[millis(snoozed), None if wakes.startswith(NO_WAKE_YEAR) else millis(wakes)]
                    if snoozed and wakes else None,
                    kind=kind, parent=parent if kind else None,
                    runs=[[millis(start), millis(end)] for start, end in runs])
            # A deleted parent never turns up, so ask for each one only once.
            missing = {t["parent"] for t in found.values() if t["parent"]} - set(found) - asked
            asked |= missing
            rows = read(f"t.thread_id IN ({','.join('?' * len(missing))})", list(missing)) if missing else []
        return found


def history(data, path):
    """Combine recorded runs with the live snapshot. Only a live thread has a current run."""
    running = {t["id"]: t for t in data["threads"]}
    recorded = {}
    if path.exists():
        try:
            recorded = open_threads(path, list(running))
        except sqlite3.Error as exc:
            data["note"] = f"T3 Code history unavailable ({exc}). Only live sessions are shown."
    # T3 Code already says whether its own idle threads are open. Terminal sessions only show up live.
    live = {**{t["id"]: t for t in data["resting_sessions"] if not (recorded and t["known"])}, **running}
    items = {}
    for key in {**recorded, **live}:
        now, saved = live.get(key), recorded.get(key)
        # An open run without a live session was cut off. Its end is unknown, so leave it out.
        runs = [run for run in saved["runs"] if run[1]] if saved else []
        if key in running:
            runs.append([now["since"], None])
        created = saved["created"] if saved else now["opened"]
        snooze = saved["snooze"] if saved else None
        if snooze and (snooze[0] > data["now"] or (snooze[1] and snooze[1] <= data["now"])):
            snooze = None  # Already awake.
        settled = saved["settled"] if saved and key not in running else None
        parent = saved["parent"] if saved else None
        items[key] = dict(
            id=key, title=" ".join((saved or now)["title"].split())[:160] or "Untitled",
            project=(saved or now)["project"] or (now or {}).get("project") or "No project",
            created=min([created, *(run[0] for run in runs)]), runs=runs, snooze=snooze, settled=settled,
            state="working" if key in running else "settled" if settled else "snoozed" if snooze else "active",
            kind=saved["kind"] if saved else None, parent=parent if parent in recorded else None,
            parentTitle=recorded[parent]["title"] if parent in recorded else None,
            recorded=bool(saved), link=thread_link(path, key) if saved else None,
            running=key in running, status=now["status"] if key in running else "idle",
            current=bool(now and now["current"]))
    return arrange(items)


def arrange(items):
    """Group families into working, active and snoozed, each child under its parent.

    A settled thread is dropped along with its side chats, except for any that still run.
    """
    children = {}
    for t in items.values():
        children.setdefault(t["parent"], []).append(t)

    def family(t, depth=0):
        below = [family(child, depth + 1) for child in children.get(t["id"], [])]
        if t["settled"]:
            below = [branch for branch in below if any(member["running"] for member in branch)]
            if not below:
                return []
        below = [branch for branch in below if branch]
        below.sort(key=latest, reverse=True)
        return [dict(t, depth=depth), *(member for branch in below for member in branch)]

    def latest(members):
        return max(run[1] or float("inf") for t in members for run in t["runs"] or [[0, t["created"]]])

    families = [members for t in children.get(None, []) if (members := family(t))]
    families.sort(key=latest, reverse=True)
    result = []
    for state in GROUPS:
        for members in families:
            # A family works as long as anyone in it does.
            group = "working" if any(t["running"] for t in members) else members[0]["state"]
            if group == state:
                result += [dict(t, group=group) for t in members]
    return result


def folder_name(cwd):
    name = Path(cwd or "").name or "Unknown folder"
    # T3 scratch folders look like 2026-12-30-some-words-1a2b3c4d.
    return re.sub(r"^\d{4}-\d\d-\d\d-(.+)-[0-9a-f]{8}$", r"\1", name)


def snapshot(folder, db):
    now = int(time.time() * 1000)
    live = sessions(folder)
    linked, known, note = {}, {}, None
    if live and db.exists():
        try:
            linked, known = t3_threads(db, [s["sessionId"] for s in live])
        except sqlite3.Error as exc:
            note = f"T3 Code details unavailable ({exc}). Parents are not shown."
    here = {os.environ.get("CLAUDE_CODE_SESSION_ID"), os.environ.get("T3CODE_THREAD_ID")} - {None, ""}
    threads, quiet, unknown = [], [], 0
    for s in live:
        status = s.get("status")
        if not status:
            unknown += 1
            continue
        key = linked.get(s["sessionId"], s["sessionId"])
        info = known.get(key, {})
        since = info.get("since") or s.get("statusUpdatedAt") or s["startedAt"]
        (quiet if status == "idle" else threads).append(dict(
            id=key, title=" ".join((info.get("title") or s.get("name") or "Untitled").split())[:160],
            project=info.get("project") or folder_name(s.get("cwd")), parent=info.get("parent"),
            known=key in known, link=thread_link(db, key) if key in known else None,
            status="running" if status == "busy" else str(status), since=min(since, now),
            opened=min(s["startedAt"], since), current=bool(here & {key, s["sessionId"]})))
    threads.sort(key=lambda t: t["since"])
    shown = {t["id"] for t in threads}
    # A parent can finish its turn while its subagents keep working.
    resting = {}
    for t in threads:
        parent = t["parent"]
        while parent and parent not in shown and parent not in resting and parent in known:
            resting[parent] = dict(id=parent, title=known[parent]["title"], parent=known[parent]["parent"])
            parent = known[parent]["parent"]
    return dict(now=now, threads=threads, resting=list(resting.values()), idle=len(quiet),
                unknown=unknown, note=note, resting_sessions=quiet)


def render(data, styles):
    payload = json.dumps(dict(**data, styles=styles)).replace("<", r"\u003c")
    return TEMPLATE.read_text(encoding="utf-8").replace("__DATA__", payload)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--style", nargs="+", choices=[*STYLES, "all"], default=DEFAULT_STYLES,
                        help="one or more views, drawn top to bottom")
    parser.add_argument("--sessions", type=Path, default=SESSIONS)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    args = parser.parse_args()
    if not args.sessions.is_dir():
        parser.error(f"No Claude Code session folder at {args.sessions}. Running threads are unknown.")
    data = snapshot(args.sessions, args.db)
    styles = STYLES if "all" in args.style else list(dict.fromkeys(args.style))
    data["history"] = history(data, args.db) if "history" in styles else []
    del data["resting_sessions"]
    links = [t["link"] for t in data["threads"] + data["history"] if t["link"]]
    data["opener"] = opener.ensure(links[0].split("/")[0]) if links else None
    page = render(data, styles)
    with tempfile.NamedTemporaryFile(mode="w", prefix="current-threads-lifetime-", suffix=".html",
                                     encoding="utf-8", delete=False) as out:
        out.write(page)
    print(json.dumps(dict(
        running=len(data["threads"]), subagents=sum(bool(t["parent"]) for t in data["threads"]),
        idle=data["idle"], unknown=data["unknown"], note=data["note"],
        threads=[dict(title=t["title"], status=t["status"],
                      minutes=round((data["now"] - t["since"]) / 60000, 1)) for t in data["threads"]],
        history=dict(**{state: sum(t["group"] == state and not t["depth"] for t in data["history"])
                        for state in GROUPS},
                     side_chats=sum(t["kind"] == "side chat" for t in data["history"]),
                     runs=sum(len(t["runs"]) for t in data["history"])),
        path=out.name), ensure_ascii=False))


if __name__ == "__main__":
    main()
