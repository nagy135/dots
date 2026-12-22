"""Static, self-contained T3 preview. All work data is escaped."""
from datetime import datetime
from html import escape
from pathlib import Path
import re

ISSUE = re.compile(r"[A-Za-z][A-Za-z0-9_]*-\d+")
COLORS = ("#426cca", "#037f79", "#8454bb", "#bd6a20", "#be4769", "#426278")


def duration(n):
    return f"{n//3600}:{n//60%60:02}:{n%60:02}"


def link(key):
    if not ISSUE.fullmatch(key):
        return escape(key)
    return f'<a href="https://agile.sensory-minds.com/issue/{key}">{key}</a>'


def render(plan):
    css = Path(__file__).with_name("review.css").read_text()
    at = datetime.fromisoformat(plan["asof"])
    rows = plan["rows"]
    total = sum(r["seconds"] for r in rows)
    planned = sum(r["seconds"] for r in rows if r["kind"] == "Planned")
    missed = sum(r["seconds"] for r in rows if r["kind"] == "Missed")
    summary = [duration(total-planned-missed) + " tracked"]
    if missed:
        summary.append(duration(missed) + " to add")
    if planned:
        summary.append(duration(planned) + " planned")
    colors, timeline, entries = {}, [], []
    for r in rows:
        kind = r["kind"]
        future = kind == "Planned"
        desc = r["description"]
        hit = ISSUE.match(desc)
        key = hit.group() if hit else ""
        label = key.split("-")[-1] if key else ("HAKRO" if "hakro" in str(r["task"]).lower() else "")
        color = colors.setdefault(key.lower() or r["task"] or r["project"], COLORS[len(colors) % len(COLORS)])
        if future:
            color = "#b36420"
        marker = "future" if future else ""
        if r["seconds"] < total * .09:
            label = ""
        timeline.append(f'<span class="{marker}" title="{escape(desc)} · {duration(r["seconds"])}" '
                        f'style="--c:{color};flex:{r["seconds"]}">{escape(label)}</span>')
        text = (f"<strong>{link(key)}</strong>" if key else "") + escape(desc[len(key):].strip())
        meta = [r["project"], r["task"]]
        if r["billable"] is not None:
            meta.append("Billable" if r["billable"] else "Non-billable")
        status = {"Split": "Estimated split", "Missed": "Add", "Planned": "Plan only"}.get(kind, kind)
        meta_text = " · ".join(escape(s) for s in meta if s)
        why = f'<small>{escape(r["evidence"])}</small>' if r["evidence"] else ""
        entries.append(f"""<div class="line {'proposed' if future else ''}" style="--c:{color}">
          <time>{r['start'][11:19]}</time><time>{r['end'][11:19]}</time>
          <div class="desc">{text}<small><b>{status}</b> · {meta_text}</small>{why}</div>
          <div class="duration">{duration(r['seconds'])}</div></div>""")
    notes = list(plan["notes"])
    if plan["full"] and plan["remaining"]:
        notes.append(f"{duration(plan['remaining'])} left unallocated toward 8 hours.")
    if planned:
        notes.append("Striped time is a forecast. Approval exports elapsed changes only.")
    if any(r["kind"] == "Running" for r in rows):
        notes.append("Running time is shown through the snapshot. The timer will stay running.")
    waiting = "".join(f'<li>{link(x["id"])} &nbsp; {escape(x["action"])}</li>' for x in plan["waiting"])
    if not waiting:
        waiting = "<li>No waiting tasks identified.</li>"
    note_html = "".join(f'<p class="note">{escape(note)}</p>' for note in notes)
    label = "Projected total" if planned else "Day so far"
    count = len(plan["operations"])
    changes = f"{count} change{'s' if count != 1 else ''} on approval" if count else "No changes to export"
    columns = ('<div class="line head"><span>Start</span><span>End</span>'
               '<span>Description &amp; project</span><span>Duration</span></div>')
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Sensory · {at.date()} · Draft</title><style>{css}</style><body><main>
    <header><div><div class="tag">Sensory &nbsp;/&nbsp; Draft · {at:%H:%M:%S} {at.tzname()}</div>
    <h1>{at:%A}, {at.day} {at:%B}</h1></div>
    <div class="total"><b>{duration(total)}</b><small>{label}</small></div></header>
    {('<div class="track">' + ''.join(timeline) + '</div>') if total else ''}
    <div class="summary"><strong>{' &nbsp;+&nbsp; '.join(summary)}</strong>
    <span>{changes}</span></div>
    {columns if entries else '<p>No time recorded yet.</p>'}
    {''.join(entries)}{note_html}
    <h2>Waiting for you</h2><ul>{waiting}</ul>
    <footer><span>Saved entries stay unchanged</span><span>Nothing submitted</span></footer>
    </main></body></html>"""
