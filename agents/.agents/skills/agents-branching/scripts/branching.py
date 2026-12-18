#!/usr/bin/env python3
"""Build a self-contained delegation graph from a read-only T3 v2 snapshot."""

import argparse
import base64
import json
import os
import sqlite3
import tempfile
from collections import Counter
from contextlib import closing
from pathlib import Path

DEFAULT_DB = Path.home() / ".t3/userdata/statev2.sqlite"
ASSETS = Path(__file__).resolve().parents[1] / "assets"
ICON_URL = "https://cdn.jsdelivr.net/npm/@lobehub/icons-static-svg@1.107.0/icons/"
LOGOS = {
    "openai": "OpenAI", "claude-color": "Claude", "gemini-color": "Gemini",
    "meta-color": "Meta", "grok": "Grok", "aionlabs": "Aion Labs", "reflection": "Reflection",
    "codex-color": "Codex", "openrouter": "OpenRouter", "opencode": "OpenCode",
    "antigravity-color": "Antigravity", "cursor": "Cursor", "kiro-color": "Kiro",
    "muse-color": "Muse", "pi": "Pi",
}


def logos(model, provider):
    """Model family first, then the routing service and T3 driver, without duplicates."""
    *route, name = (model or "").lower().split("/")
    family = name.split("-")[0]
    primary = {
        "gpt": "openai", "o1": "openai", "o3": "openai", "o4": "openai",
        "claude": "claude-color", "opus": "claude-color", "fable": "claude-color",
        "sonnet": "claude-color", "haiku": "claude-color", "gemini": "gemini-color",
        "llama": "meta-color", "grok": "grok",
    }.get(family)
    if route:
        primary = {"openai": "openai", "anthropic": "claude-color", "google": "gemini-color",
                   "meta": "meta-color", "meta-llama": "meta-color", "x-ai": "grok",
                   "aion-labs": "aionlabs", "reflection": "reflection"}.get(route[-1], primary)
    driver = {"codex": "codex-color", "claudeAgent": "claude-color",
              "antigravity": "antigravity-color", "kiro": "kiro-color",
              "muse": "muse-color"}.get(provider, provider)
    marks = [primary, *reversed(route), driver]
    return list(dict.fromkeys(mark for mark in marks if mark in LOGOS))


def rounds(tasks):
    """Split only when every previous sibling has stopped. T3 timestamps are UTC ISO."""
    groups = []
    end = ""
    for task in tasks:
        if end is not None and task["start"] >= end:
            groups.append([])
        groups[-1].append(task)
        end = max(end, task["end"]) if end is not None and task["end"] else None
    return groups


def peak(tasks):
    # Reassignments can overlap on one child. Count that child only once.
    events = []
    for task in tasks:
        if task["start"] == task["end"]:
            continue
        events.append((task["start"], 1, task["agent"]))
        if task["end"]:
            events.append((task["end"], -1, task["agent"]))
    active = Counter()
    maximum = 0
    for _, delta, agent in sorted(events):
        active[agent] += delta
        if not active[agent]:
            del active[agent]
        maximum = max(maximum, len(active))
    return maximum


def run_models(db, thread):
    return db.execute("""
        SELECT r.run_id, coalesce(json_extract(r.payload_json, '$.startedAt'), r.requested_at),
               coalesce((SELECT json_extract(p.payload_json, '$.model')
                         FROM orchestration_v2_projection_provider_turns p
                         WHERE p.run_attempt_id = json_extract(r.payload_json, '$.activeAttemptId')
                         ORDER BY p.ordinal LIMIT 1),
                        json_extract(r.payload_json, '$.modelSelection.model')),
               r.provider, json_extract(r.payload_json, '$.delegatedTaskId')
        FROM orchestration_v2_projection_runs r
        WHERE r.thread_id = ? ORDER BY r.ordinal
    """, (thread,)).fetchall()


def history(db, thread):
    root = db.execute("""
        SELECT created_at, json_extract(payload_json, '$.modelSelection.model'), default_provider
        FROM orchestration_v2_projection_threads
        WHERE thread_id = ? AND deleted_at IS NULL
    """, (thread,)).fetchone()
    if not root:
        raise ValueError("Thread unavailable in this local T3 database.")
    runs = run_models(db, thread)
    models = {run: (model, driver) for run, _, model, driver, _ in runs}
    start, model, driver = runs[0][1:4] if runs else root
    tasks = []
    seen = {thread}

    def collect(parent, owners=None):
        # Read each child thread once, even if it received several assignments.
        children = {}
        direct = []
        rows = db.execute("""
            SELECT subagent_id, child_thread_id, run_id, started_at, completed_at, status,
                   origin, json_extract(payload_json, '$.title'),
                   coalesce(json_extract(payload_json, '$.model'),
                            json_extract(payload_json, '$.modelSelection.model')), provider
            FROM orchestration_v2_projection_subagents
            WHERE thread_id = ? ORDER BY started_at, subagent_id
        """, (parent,))
        for key, child, run, begin, end, status, origin, title, name, provider in rows:
            if not begin:
                raise ValueError("T3 has an undated delegation. Cannot order this history reliably.")
            task = dict(key=key, agent=child or key, start=begin, end=end, status=status,
                        origin=origin, title=(title or "")[:160], model=name or "Unknown",
                        provider=provider, children=[])
            if owners:
                # A child can be called back. Attach its work to the matching interval.
                owner = next((o for o in reversed(owners)
                              if o["start"] <= begin and (not o["end"] or begin <= o["end"])), None)
                if not owner:
                    raise ValueError("A nested delegation falls outside its parent assignments.")
                owner["children"].append(task)
            else:
                parent_model, parent_driver = models.get(run, (model, driver))
                task["parent"] = parent_model or model
                task["parentLogos"] = logos(task["parent"], parent_driver)
                direct.append(task)
            tasks.append(task)
            if child:
                children.setdefault(child, []).append(task)
        for child, assignments in children.items():
            if child not in seen:
                seen.add(child)
                # The launch model may be an alias. Later assignments have their own run IDs.
                child_runs = run_models(db, child)
                if child_runs:
                    executed = {key: name for _, _, name, _, key in child_runs if key}
                    executed.setdefault(assignments[0]["key"], child_runs[0][2])
                    for task in assignments:
                        task["model"] = executed.get(task["key"]) or task["model"]
                collect(child, assignments)
        return direct

    direct = collect(thread)
    agents = {}
    for task in sorted(tasks, key=lambda t: t["start"]):
        del task["key"]
        task["logos"] = logos(task["model"], task.pop("provider"))
        agent = task["agent"]
        task["repeat"] = agent in agents
        task["agent"] = agents.setdefault(agent, len(agents) + 1)
        task["children"] = rounds(task["children"])
    waves = rounds(direct)
    summary = dict(model=model or "Unknown", logos=logos(model, driver), start=start, agents=len(agents),
                   assignments=len(tasks), nested=len(tasks) - len(direct),
                   peak=peak(tasks), rounds=[len(w) for w in waves],
                   statuses=Counter(t["status"] for t in tasks))
    return summary, waves


def render(summary, waves):
    used = set(summary["logos"])
    pending = list(waves)
    while pending:
        for task in pending.pop():
            used.update(task["logos"])
            used.update(task.get("parentLogos", []))
            pending.extend(task["children"])
    icons = {}
    for key in sorted(used):
        file = ASSETS / "logos" / (key + ".svg")
        src = "data:image/svg+xml;base64," + base64.b64encode(file.read_bytes()).decode("ascii")
        icons[key] = dict(name=LOGOS[key], src=src, url=ICON_URL + file.name)
    data = json.dumps(dict(**summary, waves=waves, icons=icons)).replace("<", r"\u003c")
    template = (ASSETS / "graph.html").read_text(encoding="utf-8")
    license_text = (ASSETS / "logos/LICENSE").read_text(encoding="utf-8")
    return template.replace("__ICON_LICENSE__", license_text).replace("__HISTORY__", data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--thread", default=os.environ.get("T3CODE_THREAD_ID"))
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    args = parser.parse_args()
    if not args.thread:
        parser.error("No current T3 thread. Supply --thread with a verified T3 thread ID.")
    try:
        with closing(sqlite3.connect(args.db.expanduser().resolve().as_uri() + "?mode=ro",
                                     uri=True)) as db:
            db.execute("BEGIN")
            summary, waves = history(db, args.thread)
        with tempfile.NamedTemporaryFile(mode="w", prefix="agents-branching-", suffix=".html",
                                         encoding="utf-8", delete=False) as out:
            out.write(render(summary, waves))
        print(json.dumps(dict(**summary, path=out.name)))
    except (sqlite3.Error, OSError, ValueError) as exc:
        parser.error(f"Cannot build T3 graph from {args.db}. {exc}")


if __name__ == "__main__":
    main()
