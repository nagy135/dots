#!/usr/bin/env python3
"""Render the youtrack-inbox header widget: one self-contained HTML file with the two charts
(aging timeline + who owes whom) as inline SVG. Every dot and box links to its issue.

Usage: python3 render_widget.py <data.json> <out_dir>
Prints the absolute path of the HTML file it wrote (timestamped, so viewers never cache).

data.json:
{
  "today": "2026-12-09",            # local date of the run
  "scanned": 50,                    # issues scanned
  "fyi": 28,                        # count of FYI / resolved / done issues (not drawn as items)
  "base_url": "https://agile.sensory-minds.com/issue/",   # optional, this is the default
  "items": [                        # every non-FYI issue, one entry each
    {"id": "bmwr-150", "group": "me",   "who": "a.juettner", "since": "2026-11-11",
     "summary": "Configure a maximum character entry", "ask": "decide on limits"},
    {"id": "bmwr-309", "group": "test", "who": "m.hollings", "since": "2026-10-07"},
    {"id": "bmwr-130", "group": "wait", "who": "r.denk",     "since": "2026-07-22"}
  ]
}
group:   "me"   = waits on me (needs my attention)
         "test" = I'm waiting on someone and the issue State is Testing
         "wait" = I'm waiting on someone, any other state
who:     YouTrack login of the counterpart (who asked me / whom I'm waiting on)
since:   date the ball landed on the current side (the ask, or my last action)
summary: optional, issue summary (shown in the hover tooltip)
ask:     optional, one short line: the ask (me) or what I'm waiting for (test/wait)
url:     optional, overrides base_url + id

Do not edit the layout per run; the look is fixed by design.
"""
import json, math, os, sys
from datetime import date, datetime

data = json.load(open(sys.argv[1]))
OUT = sys.argv[2]
os.makedirs(OUT, exist_ok=True)
TODAY = date.fromisoformat(data["today"])
FYI = int(data.get("fyi", 0))
SCANNED = int(data.get("scanned", 0))
BASE = data.get("base_url", "https://agile.sensory-minds.com/issue/")

def iso(s): return date.fromisoformat(s)
def esc(s): return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")

GROUPS = {"me": [], "test": [], "wait": []}
for it in data.get("items", []):
    it = dict(it)
    it["who"] = it.get("who") or "unknown"
    it["url"] = it.get("url") or BASE + it["id"]
    GROUPS[it["group"]].append(it)
CATS = [("me", "Waits on me", GROUPS["me"]),
        ("test", "Testing", GROUPS["test"]),
        ("wait", "Waiting on someone", GROUPS["wait"])]

def age(it): return max(0, (TODAY - iso(it["since"])).days)

def tip(it):
    head = it["id"] + (f" — {it['summary']}" if it.get("summary") else "")
    lines = [head, f"{it['who']} · since {it['since']} ({age(it)} d)"]
    if it.get("ask"): lines.append(it["ask"])
    return "\n".join(lines)

def link(it, inner):
    return (f'<a href="{esc(it["url"])}" target="_blank" rel="noopener noreferrer" class="lk">'
            f'<title>{esc(tip(it))}</title>{inner}</a>')

def T(x, y, s, cls="t1", size=12, anchor=None):
    a = f' text-anchor="{anchor}"' if anchor else ""
    return f'<text x="{x:.1f}" y="{y:.1f}" class="{cls}" font-size="{size}"{a}>{esc(s)}</text>'

def svg(w, h, body, label):
    return (f'<svg viewBox="0 0 {w} {h}" width="100%" role="img" aria-label="{esc(label)}" '
            f'style="max-width:{w}px;display:block">\n' + "\n".join(body) + "\n</svg>")

label = (f"{len(GROUPS['me'])} wait on me, {len(GROUPS['test'])} in Testing, "
         f"{len(GROUPS['wait'])} waiting on someone, {FYI} FYI")
W = 680

# ---------- 1: aging timeline ----------
b = []; H1 = 194; X0 = 300; X1 = 652; AX = 168; PITCH = 46; R = 4.5; MIN = 11
allitems = GROUPS["me"] + GROUPS["test"] + GROUPS["wait"]
oldest = max([age(i) for i in allitems] + [60])
def X(days): return X1 - (days / oldest) * (X1 - X0)
m = date(TODAY.year, TODAY.month, 1)
while (TODAY - m).days <= oldest:
    x = X((TODAY - m).days)
    b.append(f'<line class="ln" x1="{x:.1f}" y1="24" x2="{x:.1f}" y2="{AX+4}" stroke-opacity=".55"/>')
    b.append(T(x, AX + 16, m.strftime("%b"), "t2", 10, "middle"))
    m = date(m.year - 1, 12, 1) if m.month == 1 else date(m.year, m.month - 1, 1)
b.append(f'<line class="ln" x1="{X0-20}" y1="{AX+.5}" x2="{X1+4}" y2="{AX+.5}"/>')
b.append(f'<line class="ln" x1="{X1}" y1="22" x2="{X1}" y2="{AX}" stroke-width="1.5"/>')
b.append(T(X1 + 5, 16, "today", "t2", 10, "end"))
b.append(T(X0 - 20, 16, "waiting since", "t2", 10))
for li, (cls, lab, items) in enumerate(CATS):
    yc = 46 + li * PITCH; n = len(items)
    b.append(f'<circle class="c-{cls}" cx="29" cy="{yc}" r="5"/>')
    b.append(T(42, yc + 7, str(n), "t1 b", 20))
    b.append(T(42 + len(str(n)) * 12 + 6, yc + 4, lab, "t1", 11))
    placed = []
    srt = sorted(items, key=lambda i: -age(i))
    for it in srt:
        x = X(age(it)); best = None
        for off in (0, -11, 11, -22, 22):
            y = yc + off
            dist = min([math.hypot(x - px, y - py) for px, py in placed] or [99])
            if dist >= MIN: best = (x, y); break
            if best is None or dist > best[2]: best = (x, y, dist)
        placed.append(best[:2])
    for it, (x, y) in zip(srt, placed):
        b.append(link(it, f'<circle class="hit" cx="{x:.1f}" cy="{y:.1f}" r="8"/>'
                          f'<circle class="mk c-{cls}" cx="{x:.1f}" cy="{y:.1f}" r="{R}"/>'))
    if srt:
        o = srt[0]; x, y = placed[0]
        b.append(link(o, T(x - 10, y + 3.5, f"{o['id']} · {age(o)} d", "t2 lt", 10, "end")))
b.append(f'<rect class="c-fyi" x="24" y="{AX+7}" width="10" height="10" rx="2"/>')
b.append(T(42, AX + 16, f"{FYI} FYI / done · {SCANNED} scanned", "t2", 11))
svg1 = svg(W, H1, b, "Aging: " + label)

# ---------- 2: who owes whom ----------
b = []; people = {}
for cls, _, items in CATS:
    for it in items:
        people.setdefault(it["who"], {"me": [], "test": [], "wait": []})[cls].append(it)
def cnt(p): return [len(p["me"]), len(p["test"]), len(p["wait"])]
rows = sorted(people.items(), key=lambda kv: (-len(kv[1]["me"]), -sum(cnt(kv[1])), kv[0]))
MAXR = 6
if len(rows) > MAXR:
    rest = rows[MAXR - 1:]
    merged = {k: [it for _, p in rest for it in p[k]] for k in ("me", "test", "wait")}
    rows = rows[:MAXR - 1] + [(f"+{len(rest)} others", merged)]
AXX = 210; RH = 20; Y0 = 52; S = 14
bottom = Y0 + (max(len(rows), 1) - 1) * RH + 14; H2 = max(bottom + 14, 180)
maxL = max([len(p["me"]) for _, p in rows] + [1])
maxRt = max([len(p["test"]) + len(p["wait"]) for _, p in rows] + [1])
pL = max(5, min(16, (AXX - 4 - 140) // maxL)); pR = max(5, min(16, (410 - AXX - 4) // maxRt))
b.append(T(AXX - 8, 30, "they wait on me", "t2", 10, "end"))
b.append(T(AXX + 8, 30, "I wait on them", "t2", 10))
b.append(f'<line class="ln" x1="{AXX}.5" y1="20" x2="{AXX}.5" y2="{bottom}"/>')
if not rows:
    b.append(T(AXX + 8, Y0 + 4, "nobody", "t2", 12))
def box(it, cls, x, w, yc):
    return link(it, f'<rect class="hit" x="{x-1}" y="{yc-S/2-3}" width="{w+2}" height="{S+6}"/>'
                    f'<rect class="mk c-{cls}" x="{x}" y="{yc-S/2}" width="{w}" height="{S}" rx="{min(3, w/2)}"/>')
for i, (name, p) in enumerate(rows):
    yc = Y0 + i * RH
    b.append(T(24, yc + 4, name, "t1", 12))
    left = sorted(p["me"], key=lambda it: -age(it))              # oldest nearest the axis
    for k, it in enumerate(left):
        b.append(box(it, "me", AXX - 4 - (k + 1) * pL + 2, pL - 2, yc))
    if left: b.append(T(AXX - 4 - len(left) * pL - 4, yc + 4, str(len(left)), "t2", 11, "end"))
    right = ([("test", it) for it in sorted(p["test"], key=lambda it: -age(it))] +
             [("wait", it) for it in sorted(p["wait"], key=lambda it: -age(it))])
    for k, (cls, it) in enumerate(right):
        b.append(box(it, cls, AXX + 4 + k * pR, pR - 2, yc))
    if right: b.append(T(AXX + 4 + len(right) * pR + 4, yc + 4, str(len(right)), "t2", 11))
b.append(f'<line class="ln" x1="440.5" y1="20" x2="440.5" y2="{bottom}"/>')
for i, (cls, lab, items) in enumerate(CATS):
    y = 56 + i * 40; n = len(items)
    b.append(f'<rect class="c-{cls}" x="460" y="{y-14}" width="12" height="12" rx="3"/>')
    b.append(T(482, y, str(n), "t1 b", 26))
    b.append(T(482 + len(str(n)) * 16 + 8, y - 2, lab, "t1", 12))
b.append(f'<rect class="c-fyi" x="461" y="{bottom-10}" width="10" height="10" rx="2"/>')
b.append(T(482, bottom - 1, f"{FYI} FYI / done", "t2", 11))
svg2 = svg(W, H2, b, "Who owes whom: " + label)

STYLE = """
:root{color-scheme:light dark}
.yt{display:flex;flex-direction:column;gap:12px;
  font-family:var(--font-sans,-apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,Arial,sans-serif)}
.t1{fill:var(--foreground,#191919)}.t2{fill:var(--muted-foreground,#666666)}
.b{font-weight:700}
.ln{stroke:var(--border,#d9d9d9);fill:none}
.c-me{fill:#f47230}.c-test{fill:#00b894}.c-wait{fill:#257de0}.c-fyi{fill:#d9d9d9}
@media (prefers-color-scheme:dark){
  .t1{fill:var(--foreground,#efefef)}.t2{fill:var(--muted-foreground,#9c9c9c)}
  .ln{stroke:var(--border,#3a3a3a)}
  .c-me{fill:#e76624}.c-test{fill:#00a888}.c-wait{fill:#338ced}.c-fyi{fill:#3a3a3a}}
.hit{fill:transparent;pointer-events:all}
.lk{cursor:pointer;outline:none}
.lk .mk{transition:opacity .12s}
.lk:hover .mk,.lk:focus-visible .mk{stroke:var(--foreground,#191919);stroke-width:1.5}
.lk:hover .lt,.lk:focus-visible .lt{fill:var(--foreground,#191919);text-decoration:underline}
"""

html = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>YouTrack inbox — {esc(TODAY.isoformat())}</title>
<style>{STYLE}</style></head>
<body><div class="yt">
{svg1}
{svg2}
</div></body></html>
"""
stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
path = os.path.abspath(os.path.join(OUT, f"youtrack-inbox-{stamp}.html"))
open(path, "w").write(html)
print(path)
