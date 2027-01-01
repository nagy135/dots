#!/usr/bin/env python3
"""Draw the Claude Code threads running on this and other machines as a self-contained HTML graph."""

import argparse
import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

SESSIONS = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "sessions"
DEFAULT_DB = Path.home() / ".t3/userdata/statev2.sqlite"
# Other machines with T3 Code, as SSH destinations. Only the Mac can log in to them.
MACHINES = {"nixpi": "infiniter@nixpi.tail6650cb.ts.net", "t3os-1": "t3os-1"}
STYLES = ["lanes", "skyline", "branches", "burst", "staircase", "ticks", "history"]
DEFAULT_STYLES = ["lanes", "skyline", "history"]
GROUPS = ["working", "active", "snoozed"]
DAY = 24 * 60 * 60 * 1000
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
                        ORDER BY r.ordinal DESC LIMIT 1),
                       (SELECT max(r.completed_at) FROM orchestration_v2_projection_runs r
                        WHERE r.thread_id = t.thread_id)
                FROM orchestration_v2_projection_threads t
                LEFT JOIN projection_projects p ON p.project_id = t.project_id
                WHERE t.thread_id = ?
            """, (thread,)).fetchone()
            if row:
                threads[thread] = dict(title=row[0], project=row[1], parent=row[2], since=millis(row[3]),
                                       ended=millis(row[4]))
                if row[2]:
                    pending.append(row[2])
        return dict(linked), threads


def environment_of(path):
    """This T3 Code's part of a thread link."""
    try:
        return quote((path.parent / "environment-id").read_text(encoding="utf-8").strip(), safe="") or None
    except OSError:
        return None


def thread_link(path, thread):
    """Path shared by t3code://threads/ and https://app.t3.codes/threads/."""
    environment = environment_of(path)
    return f"{environment}/{quote(thread, safe='')}" if environment else None


def open_threads(path, extra, settled_since=None):
    """Every unsettled Claude thread, plus the running ones, with all recorded runs.

    Parents of side chats and subagents come along too, even when they are settled.
    So does every subagent below an open thread, whichever provider ran it.
    With settled_since, read the settled threads that worked after that time instead,
    their side chats, and Claude subagents whose parent belongs to another provider.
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
                       json_extract(t.payload_json, '$.lineage.parentThreadId'), t.default_provider, up.title
                FROM orchestration_v2_projection_threads t
                LEFT JOIN projection_projects p ON p.project_id = t.project_id
                LEFT JOIN orchestration_v2_projection_threads up
                  ON up.thread_id = json_extract(t.payload_json, '$.lineage.parentThreadId') AND up.deleted_at IS NULL
                WHERE t.deleted_at IS NULL AND ({where})
            """, values).fetchall()

        found, asked, opened = {}, set(), set()
        rows = read("""t.default_provider = 'claudeAgent'
            AND (t.archived_at IS NOT NULL OR json_extract(t.payload_json, '$.settledOverride') = 'settled'
                 OR (json_extract(t.payload_json, '$.lineage.sideChat') AND (up.archived_at IS NOT NULL
                     OR json_extract(up.payload_json, '$.settledOverride') = 'settled')))
            AND (json_extract(t.payload_json, '$.lineage.relationshipToParent') IS NOT 'subagent'
                 OR up.default_provider IS NOT 'claudeAgent')
            AND (EXISTS (SELECT 1 FROM orchestration_v2_projection_runs r
                         WHERE r.thread_id = t.thread_id AND r.completed_at > ?)
                 OR EXISTS (SELECT 1 FROM orchestration_v2_projection_subagents s
                            WHERE s.child_thread_id = t.thread_id AND s.completed_at > ?))""", [settled_since] * 2,
        ) if settled_since else read(f"""t.thread_id IN ({",".join("?" * len(extra))}) OR (
            t.default_provider = 'claudeAgent' AND t.archived_at IS NULL
            AND json_extract(t.payload_json, '$.settledOverride') IS NOT 'settled'
            AND json_extract(t.payload_json, '$.lineage.relationshipToParent') IS NOT 'subagent')""", extra)
        while rows:
            for (thread, title, project, created, archived, settled, settled_at, snoozed, wakes,
                 kind, parent, provider, above_title) in rows:
                runs = db.execute("""
                    SELECT json_extract(payload_json, '$.startedAt'), completed_at
                    FROM orchestration_v2_projection_runs
                    WHERE thread_id = ? AND json_extract(payload_json, '$.startedAt') IS NOT NULL
                    ORDER BY ordinal
                """, (thread,)).fetchall()
                native = kind == "subagent" and not runs
                if native:  # A provider's own subagents only have a record on their parent.
                    runs = db.execute("""
                        SELECT started_at, completed_at FROM orchestration_v2_projection_subagents
                        WHERE child_thread_id = ? AND started_at IS NOT NULL ORDER BY started_at
                    """, (thread,)).fetchall()
                if kind == "subagent":
                    settled = archived = None  # T3 Code settles every subagent as soon as it starts.
                found[thread] = dict(
                    own_session=provider == "claudeAgent" and not native,
                    title=title, project=project, created=millis(created),
                    settled=millis(settled_at if settled else archived) if settled or archived else None,
                    snooze=[millis(snoozed), None if wakes.startswith(NO_WAKE_YEAR) else millis(wakes)]
                    if snoozed and wakes else None,
                    kind=kind, parent=parent if kind else None, parent_title=above_title,
                    runs=[[millis(start), millis(end)] for start, end in runs])
            # A deleted parent never turns up, so ask for each one only once.
            missing = {t["parent"] for t in found.values() if t["parent"]} - set(found) - asked
            if settled_since:
                missing = set()  # An open parent already has its own row.
            asked |= missing
            rows = read(f"t.thread_id IN ({','.join('?' * len(missing))})", list(missing)) if missing else []
            above = {key for key, t in found.items() if settled_since or not t["settled"]} - opened
            opened |= above
            if above:
                rows += [row for row in read(f"""
                    json_extract(t.payload_json, '$.lineage.relationshipToParent') = 'subagent'
                    AND json_extract(t.payload_json, '$.lineage.parentThreadId')
                        IN ({",".join("?" * len(above))})""", list(above)) if row[0] not in found]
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
        elif saved and saved["kind"] == "subagent" and not saved["own_session"]:
            # No Claude session to check, so take T3 Code's word that it is still going.
            runs += [run for run in saved["runs"][-1:] if not run[1]]
        busy = bool(runs) and runs[-1][1] is None
        created = saved["created"] if saved else now["opened"]
        snooze = saved["snooze"] if saved else None
        if snooze and (snooze[0] > data["now"] or (snooze[1] and snooze[1] <= data["now"])):
            snooze = None  # Already awake.
        settled = saved["settled"] if saved and not busy else None
        parent = saved["parent"] if saved else None
        items[key] = dict(
            id=key, title=" ".join((saved or now)["title"].split())[:160] or "Untitled",
            project=(saved or now)["project"] or (now or {}).get("project") or "No project",
            created=min([created, *(run[0] for run in runs)]), runs=runs, snooze=snooze, settled=settled,
            state="working" if busy else "settled" if settled else "snoozed" if snooze else "active",
            kind=saved["kind"] if saved else None, parent=parent if parent in recorded else None,
            parentTitle=recorded[parent]["title"] if parent in recorded else None,
            recorded=bool(saved), link=thread_link(path, key) if saved else None,
            running=busy, status=now["status"] if key in running else "running" if busy else "idle",
            current=bool(now and now["current"]))
    # Between turns, busy only because of subagents: that time is theirs, not the thread's own.
    helped = set()
    for t in items.values():
        while t["running"] and t["kind"] == "subagent" and t["parent"] in items:
            t = items[t["parent"]]
            helped.add(t["id"])
    for key in helped & {t["id"] for t in data["threads"] if t["between"]}:
        items[key]["runs"].pop()
        items[key].update(running=False, status="idle")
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
        below.sort(key=lambda branch: branch[0]["created"])  # In the order they were started.
        return [dict(t, depth=depth), *(member for branch in below for member in branch)]

    result = []
    for members in filter(None, map(family, children.get(None, []))):
        # A family works as long as anyone in it does.
        group = "working" if any(t["running"] for t in members) else members[0]["state"]
        result += [dict(t, group=group) for t in members]
    return in_order(result)


def families(items):
    """Split rows into families. Each starts with a thread that has no parent among them."""
    result = []
    for t in items:
        if not t["depth"]:
            result.append([])
        result[-1].append(t)
    return result


def in_order(items):
    """Sort families by group, then by their latest work."""
    def latest(members):
        return max(run[1] or float("inf") for t in members for run in t["runs"] or [[0, t["created"]]])

    ordered = sorted(families(items), key=latest, reverse=True)
    ordered.sort(key=lambda members: GROUPS.index(members[0]["group"]))
    return [t for members in ordered for t in members]


def settled_history(data, path):
    """Settled threads that worked since data["start"], each followed by its subthreads.

    Compact, because there can be hundreds: only what differs from the page's defaults.
    """
    if not path.exists():
        return []
    since = datetime.fromtimestamp(data["start"] / 1000, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
    try:
        found = open_threads(path, [], since)
    except sqlite3.Error:
        return []  # The note already says that the database is unavailable.
    shown = {t["id"] for t in data["history"]}
    found = {key: t for key, t in found.items() if key not in shown}
    children, result = {}, []
    for key, t in found.items():
        children.setdefault(t["parent"] if t["parent"] in found else None, []).append(key)

    def add(key, depth):
        t = found[key]
        runs = [run for run in t["runs"] if run[1]]
        item = dict(id=key, title=" ".join(t["title"].split())[:160] or "Untitled",
                    created=min([t["created"], *(run[0] for run in runs)]), runs=runs, depth=depth)
        item.update({name: value for name, value in dict(
            project=t["project"], settled=t["settled"], kind=t["kind"],
            parentTitle=t["parent_title"] if t["parent"] else None).items() if value})
        result.append(item)
        for child in sorted(children.get(key, []), key=lambda child: found[child]["created"]):
            add(child, depth + 1)

    for key in children.get(None, []):
        add(key, 0)
    return result


def workers(data):
    """List everything working now: threads, and subagents that have no session of their own.

    A thread that is only waiting for its subagents gives way to them.
    """
    items = {t["id"]: t for t in data["history"]}
    live = {t["id"]: t for t in data["threads"]}
    working = [t for t in data["history"] if t["running"]]
    data["threads"] = sorted((live.get(t["id"]) or dict(
        id=t["id"], title=t["title"], project=t["project"], link=t["link"], status=t["status"],
        parent=t["parent"] if t["kind"] == "subagent" else None, since=t["runs"][-1][0],
        opened=t["created"], current=t["current"]) for t in working), key=lambda t: t["since"])
    shown, resting = {t["id"] for t in working}, {}
    for t in data["threads"]:
        parent = items.get(t["parent"])
        while parent and parent["id"] not in shown and parent["id"] not in resting:
            above = parent["parent"] if parent["kind"] == "subagent" else None
            resting[parent["id"]] = dict(id=parent["id"], title=parent["title"], parent=above)
            parent = items.get(above)
    data["resting"] = list(resting.values())


def reach(data):
    """How far the skyline goes back: at least a day, and a little past the oldest open thread."""
    return data["now"] - max([DAY, *(data["now"] - t["created"] for t in data["history"])]) * 103 // 100


def skyline(data, path):
    """How many threads and subagents worked at each moment, settled ones included."""
    now, start = data["now"], data["start"]
    spans, listed = {}, {t["id"] for t in data["history"]}
    if path.exists():
        since = datetime.fromtimestamp(start / 1000, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
        try:
            with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
                db.execute("BEGIN")
                threads = {row[0]: row[1:] for row in db.execute("""
                    SELECT thread_id, default_provider = 'claudeAgent',
                           CASE json_extract(payload_json, '$.lineage.relationshipToParent')
                             WHEN 'subagent' THEN json_extract(payload_json, '$.lineage.parentThreadId') END
                    FROM orchestration_v2_projection_threads""")}
                done = db.execute("""
                    SELECT thread_id, json_extract(payload_json, '$.startedAt'), completed_at
                    FROM orchestration_v2_projection_runs
                    WHERE completed_at > ? AND json_extract(payload_json, '$.startedAt') IS NOT NULL
                    UNION ALL
                    SELECT child_thread_id, started_at, completed_at
                    FROM orchestration_v2_projection_subagents s
                    WHERE completed_at > ? AND started_at IS NOT NULL AND NOT EXISTS (
                        SELECT 1 FROM orchestration_v2_projection_runs r WHERE r.thread_id = s.child_thread_id)
                """, (since, since)).fetchall()
        except sqlite3.Error:
            return None  # The note already says that the database is unavailable.

        def ours(thread):
            """Claude threads and those with a row, plus whatever works for them."""
            seen = set()
            while thread in threads and thread not in seen:
                seen.add(thread)
                claude, parent = threads[thread]
                if claude or thread in listed:
                    return True
                thread = parent
            return False

        for thread, begin, end in done:
            if ours(thread):
                spans.setdefault((thread, bool(threads[thread][1])), []).append([millis(begin), millis(end)])
    # Live work comes from the snapshot, so the last step always equals the count above the graph.
    for t in data["threads"]:
        spans.setdefault((t["id"], bool(t["parent"])), []).append([t["since"], now])
    changes = {}
    for (_, helper), runs in spans.items():
        last = start
        for begin, end in sorted(runs):
            begin, end = max(begin, last), min(end, now)
            if end > begin:
                changes.setdefault(begin, [0, 0])[helper] += 1
                if end < now:
                    changes.setdefault(end, [0, 0])[helper] -= 1
                last = end
    steps, count = [[start, 0, 0]], [0, 0]
    for at in sorted(changes):
        count = [count[0] + changes[at][0], count[1] + changes[at][1]]
        if at == start:
            steps = []
        steps.append([at, *count])
    return steps


def add_up(skylines, start):
    """Sum the counts of several machines, from start on."""
    changes = {start: [0, 0]}
    for steps in skylines:
        before = [0, 0]
        for at, *count in steps:
            change = changes.setdefault(max(at, start), [0, 0])
            for kind in range(2):
                change[kind] += count[kind] - before[kind]
            before = count
    steps, count = [], [0, 0]
    for at in sorted(changes):
        count = [count[0] + changes[at][0], count[1] + changes[at][1]]
        steps.append([at, *count])
    return steps


def ask(address):
    """Run this file on another machine, without installing it there. None if that fails."""
    run = "python3 - --export"
    command = f"if command -v python3 >/dev/null; then {run}; else nix-shell -p python3 --run '{run}'; fi"
    try:
        done = subprocess.run(["ssh", "-C", "-o", "BatchMode=yes", "-o", "ConnectTimeout=4", address, command],
                              input=Path(__file__).read_bytes(), capture_output=True, timeout=25)
        other = json.loads(done.stdout)
        other["ahead"] = other["now"] - time.time() * 1000
        return other
    except (OSError, subprocess.TimeoutExpired, ValueError, KeyError, TypeError):
        return None


def include(data, others):
    """Add what other machines reported. Their rows carry the machine's name."""
    notes = [data["note"]]
    for name, other in others.items():
        if not other:
            notes.append(f"{name} could not be read, so its threads are missing.")
            continue
        if other["note"]:
            notes.append(f"{name}: {other['note']}")
        if abs(other["ahead"]) > 60000:
            notes.append(f"The clock of {name} is off by {abs(other['ahead']) / 60000:.0f} minutes, and so are its times.")
        recent = [t for members in families(other["settled"]) for t in members
                  if any(run[1] > data["start"] for member in members for run in member["runs"])]
        for key, items in dict(threads=other["threads"], resting=other["resting"],
                               history=other["history"], settled=recent).items():
            data[key] += [dict(t, machine=name) for t in items]
        data["idle"] += other["idle"]
        data["unknown"] += other["unknown"]
        data["places"][name] = other["places"][""]
    if data["skyline"]:
        data["skyline"] = add_up([data["skyline"], *(o["skyline"] for o in others.values() if o and o["skyline"])],
                                 data["start"])
    data["threads"].sort(key=lambda t: t["since"])
    data["history"] = in_order(data["history"])
    data["note"] = " ".join(filter(None, notes)) or None
    data["now"] = int(time.time() * 1000)  # The others answered a little later.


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
        # Background work keeps a session busy after its turn. Never count back past that turn's end.
        since = info.get("since") or max(s.get("statusUpdatedAt") or s["startedAt"], info.get("ended") or 0)
        (quiet if status == "idle" else threads).append(dict(
            id=key, title=" ".join((info.get("title") or s.get("name") or "Untitled").split())[:160],
            project=info.get("project") or folder_name(s.get("cwd")), parent=info.get("parent"),
            known=key in known, between=key in known and not info.get("since"), link=thread_link(db, key) if key in known else None,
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
    template = Path(__file__).resolve().parents[1] / "assets/graph.html"
    return template.read_text(encoding="utf-8").replace("__DATA__", payload)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--style", nargs="+", choices=[*STYLES, "all"], default=DEFAULT_STYLES,
                        help="one or more views, drawn top to bottom")
    parser.add_argument("--sessions", type=Path, default=SESSIONS)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    parser.add_argument("--local", action="store_true", help="leave out other machines")
    parser.add_argument("--export", action="store_true",
                        help="print everything this machine knows as JSON, for a graph drawn elsewhere")
    args = parser.parse_args()
    if not args.sessions.is_dir():
        parser.error(f"No Claude Code session folder at {args.sessions}. Running threads are unknown.")
    machines = MACHINES if sys.platform == "darwin" and not (args.local or args.export) else {}
    with ThreadPoolExecutor() as pool:
        answers = {name: pool.submit(ask, address) for name, address in machines.items()}
        data = snapshot(args.sessions, args.db)
        data["history"] = history(data, args.db)
        workers(data)
        others = {name: answer.result() for name, answer in answers.items()}
    data["places"] = {"": environment_of(args.db)}  # Settled threads build their link from it.
    # All machines share one time axis, so the oldest open thread anywhere decides where it starts.
    data["reach"] = reach(data)
    data["start"] = 0 if args.export else min([data["reach"], *(o["reach"] for o in others.values() if o)])
    if args.export:
        data["skyline"], data["settled"] = skyline(data, args.db), settled_history(data, args.db)
        return print(json.dumps(data))
    styles = STYLES if "all" in args.style else list(dict.fromkeys(args.style))
    data["skyline"] = skyline(data, args.db) if "skyline" in styles else None
    data["settled"] = settled_history(data, args.db) if "history" in styles else []
    if others:
        include(data, others)
    peak = None
    if steps := data["skyline"]:
        day = [step for step, after in zip(steps, [*steps[1:], [data["now"]]]) if after[0] > data["now"] - DAY]
        peak = max(day, key=lambda step: step[1] + step[2])
        # Times as differences keep months of steps small.
        data["skyline"] = [value for before, step in zip([[0], *steps], steps)
                           for value in (step[0] - before[0], *step[1:])]
    if "history" not in styles:
        data["history"], data["settled"] = [], []
    del data["resting_sessions"]
    import opener  # Not at the top, because other machines only receive this file.
    data["opener"] = opener.ensure(filter(None, data["places"].values()))
    page = render(data, styles)
    with tempfile.NamedTemporaryFile(mode="w", prefix="current-threads-lifetime-", suffix=".html",
                                     encoding="utf-8", delete=False) as out:
        out.write(page)
    print(json.dumps(dict(
        running=len(data["threads"]), subagents=sum(bool(t["parent"]) for t in data["threads"]),
        idle=data["idle"], unknown=data["unknown"], note=data["note"],
        machines={name or "this machine": sum(t.get("machine", "") == name for t in data["threads"])
                  if name in data["places"] else "not readable" for name in ["", *others]},
        threads=[dict(title=t["title"], machine=t.get("machine"), status=t["status"],
                      minutes=round((data["now"] - t["since"]) / 60000, 1)) for t in data["threads"]],
        peak_24h=dict(count=peak[1] + peak[2], at=time.strftime("%H:%M", time.localtime(peak[0] / 1000)))
        if peak else None,
        history=dict(**{state: sum(t["group"] == state and not t["depth"] for t in data["history"])
                        for state in GROUPS},
                     subagents=sum(t["kind"] == "subagent" for t in data["history"]),
                     side_chats=sum(t["kind"] == "side chat" for t in data["history"]),
                     runs=sum(len(t["runs"]) for t in data["history"])),
        path=out.name), ensure_ascii=False))


if __name__ == "__main__":
    main()
