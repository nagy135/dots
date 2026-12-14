#!/usr/bin/env python3
"""Render the two youtrack-inbox header charts (aging timeline + who owes whom) as static SVGs.

Usage: python3 render_charts.py <data.json> <out_dir>
Prints the absolute paths of the two SVGs it wrote (aging first, people second).

data.json:
{
  "today": "2026-12-09",            # local date of the run
  "scanned": 50,                    # issues scanned
  "fyi": 28,                        # count of FYI / resolved / done issues (not drawn as items)
  "items": [                        # every non-FYI issue, one entry each
    {"id": "bmwr-150", "group": "me",   "who": "a.juettner", "since": "2026-11-11"},
    {"id": "bmwr-309", "group": "test", "who": "m.hollings", "since": "2026-10-07"},
    {"id": "bmwr-130", "group": "wait", "who": "r.denk",     "since": "2026-07-22"}
  ]
}
group: "me"   = waits on me (needs my attention)
       "test" = I'm waiting on someone and the issue State is Testing
       "wait" = I'm waiting on someone, any other state
who:   YouTrack login of the counterpart (who asked me / whom I'm waiting on)
since: date the ball landed on the current side (the ask, or my last action)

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

def iso(s): return date.fromisoformat(s)
GROUPS = {"me": [], "test": [], "wait": []}
for it in data.get("items", []):
    GROUPS[it["group"]].append((it["id"], it.get("who") or "unknown", it["since"]))
CATS = [("me", "Waits on me", GROUPS["me"]),
        ("test", "Testing", GROUPS["test"]),
        ("wait", "Waiting on someone", GROUPS["wait"])]

FONT = '-apple-system, BlinkMacSystemFont, &quot;Segoe UI&quot;, Helvetica, Arial, sans-serif'
STYLE = '''<style>
.f-bg{fill:#ffffff}.f-t1{fill:#191919}.f-t2{fill:#666666}
.f-me{fill:#f47230}.f-test{fill:#00b894}.f-wait{fill:#257de0}.f-fyi{fill:#d9d9d9}
.f-line{stroke:#d9d9d9;fill:none}.f-b{font-weight:700}.f-sb{font-weight:600}
@media (prefers-color-scheme: dark){
.f-bg{fill:#191919}.f-t1{fill:#efefef}.f-t2{fill:#9c9c9c}
.f-me{fill:#e76624}.f-test{fill:#00a888}.f-wait{fill:#338ced}.f-fyi{fill:#3a3a3a}
.f-line{stroke:#3a3a3a}}
</style>'''

def esc(s): return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
def svg(w, h, body, title):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
            f'font-family="{FONT}" role="img" aria-label="{esc(title)}">\n{STYLE}\n'
            f'<rect class="f-bg" width="{w}" height="{h}" rx="12"/>\n' + "\n".join(body) + "\n</svg>\n")
def T(x, y, s, cls="f-t1", size=12, anchor=None, extra=""):
    a = f' text-anchor="{anchor}"' if anchor else ""
    return f'<text x="{x:.1f}" y="{y:.1f}" class="{cls}" font-size="{size}"{a}{extra}>{esc(s)}</text>'
def age(x): return max(0, (TODAY - iso(x[2])).days)

title = (f"{len(GROUPS['me'])} wait on me, {len(GROUPS['test'])} in Testing, "
         f"{len(GROUPS['wait'])} waiting on someone, {FYI} FYI")
W = 680
stamp = datetime.now().strftime("%Y%m%d-%H%M%S")

# ---------- 1: aging timeline ----------
b = []; H = 194; X0 = 300; X1 = 652; AX = 168; PITCH = 46; R = 4.5; MIN = 11
allitems = GROUPS["me"] + GROUPS["test"] + GROUPS["wait"]
oldest = max([age(i) for i in allitems] + [60])
def X(days): return X1 - (days / oldest) * (X1 - X0)
m = date(TODAY.year, TODAY.month, 1)
while (TODAY - m).days <= oldest:
    x = X((TODAY - m).days)
    b.append(f'<line class="f-line" x1="{x:.1f}" y1="24" x2="{x:.1f}" y2="{AX+4}" stroke-opacity=".55"/>')
    b.append(T(x, AX + 16, m.strftime("%b"), "f-t2", 10, "middle"))
    m = date(m.year - 1, 12, 1) if m.month == 1 else date(m.year, m.month - 1, 1)
b.append(f'<line class="f-line" x1="{X0-20}" y1="{AX+.5}" x2="{X1+4}" y2="{AX+.5}"/>')
b.append(f'<line class="f-line" x1="{X1}" y1="22" x2="{X1}" y2="{AX}" stroke-width="1.5"/>')
b.append(T(X1 + 5, 16, "today", "f-t2", 10, "end"))
b.append(T(X0 - 20, 16, "waiting since", "f-t2", 10))
for li, (cls, label, items) in enumerate(CATS):
    yc = 46 + li * PITCH; n = len(items)
    b.append(f'<circle class="f-{cls}" cx="29" cy="{yc}" r="5"/>')
    b.append(T(42, yc + 7, str(n), "f-t1 f-b", 20))
    b.append(T(42 + len(str(n)) * 12 + 6, yc + 4, label, "f-t1", 11))
    placed = []
    for it in sorted(items, key=lambda i: -age(i)):
        x = X(age(it)); best = None
        for off in (0, -11, 11, -22, 22):
            y = yc + off
            dist = min([math.hypot(x - px, y - py) for px, py in placed] or [99])
            if dist >= MIN: best = (x, y); break
            if best is None or dist > best[2]: best = (x, y, dist)
        placed.append(best[:2])
    for x, y in placed:
        b.append(f'<circle class="f-{cls}" cx="{x:.1f}" cy="{y:.1f}" r="{R}"/>')
    if items:
        o = max(items, key=age); x, y = placed[0]
        b.append(T(x - 10, y + 3.5, f"{o[0]} · {age(o)} d", "f-t2", 10, "end"))
b.append(f'<rect class="f-fyi" x="24" y="{AX+7}" width="10" height="10" rx="2"/>')
b.append(T(42, AX + 16, f"{FYI} FYI / done · {SCANNED} scanned", "f-t2", 11))
p1 = os.path.abspath(os.path.join(OUT, f"youtrack-inbox-aging-{stamp}.svg"))
open(p1, "w").write(svg(W, H, b, title))

# ---------- 2: who owes whom ----------
b = []; people = {}
for ci, (cls, _, items) in enumerate(CATS):
    for it in items:
        people.setdefault(it[1], [0, 0, 0])[ci] += 1
rows = sorted(people.items(), key=lambda kv: (-kv[1][0], -sum(kv[1]), kv[0]))
MAXR = 6
if len(rows) > MAXR:
    rest = rows[MAXR - 1:]
    rows = rows[:MAXR - 1] + [(f"+{len(rest)} others", [sum(r[1][k] for r in rest) for k in range(3)])]
AXX = 210; RH = 20; Y0 = 52; S = 14
bottom = Y0 + (max(len(rows), 1) - 1) * RH + 14; H = max(bottom + 14, 180)
maxL = max([r[1][0] for r in rows] + [1]); maxRt = max([r[1][1] + r[1][2] for r in rows] + [1])
pL = max(5, min(16, (AXX - 4 - 140) // maxL)); pR = max(5, min(16, (410 - AXX - 4) // maxRt))
b.append(T(AXX - 8, 30, "they wait on me", "f-t2", 10, "end"))
b.append(T(AXX + 8, 30, "I wait on them", "f-t2", 10))
b.append(f'<line class="f-line" x1="{AXX}.5" y1="20" x2="{AXX}.5" y2="{bottom}"/>')
if not rows:
    b.append(T(AXX + 8, Y0 + 4, "nobody", "f-t2", 12))
for i, (name, (a, t, w)) in enumerate(rows):
    yc = Y0 + i * RH
    b.append(T(24, yc + 4, name, "f-t1", 12))
    for k in range(a):
        b.append(f'<rect class="f-me" x="{AXX-4-(k+1)*pL+2}" y="{yc-S/2}" width="{pL-2}" height="{S}" rx="{min(3,(pL-2)/2)}"/>')
    if a: b.append(T(AXX - 4 - a * pL - 4, yc + 4, str(a), "f-t2", 11, "end"))
    for k in range(t + w):
        b.append(f'<rect class="f-{"test" if k < t else "wait"}" x="{AXX+4+k*pR}" y="{yc-S/2}" width="{pR-2}" height="{S}" rx="{min(3,(pR-2)/2)}"/>')
    if t + w: b.append(T(AXX + 4 + (t + w) * pR + 4, yc + 4, str(t + w), "f-t2", 11))
b.append(f'<line class="f-line" x1="440.5" y1="20" x2="440.5" y2="{bottom}"/>')
for i, (cls, label, items) in enumerate(CATS):
    y = 56 + i * 40; n = len(items)
    b.append(f'<rect class="f-{cls}" x="460" y="{y-14}" width="12" height="12" rx="3"/>')
    b.append(T(482, y, str(n), "f-t1 f-b", 26))
    b.append(T(482 + len(str(n)) * 16 + 8, y - 2, label, "f-t1", 12))
b.append(f'<rect class="f-fyi" x="461" y="{bottom-10}" width="10" height="10" rx="2"/>')
b.append(T(482, bottom - 1, f"{FYI} FYI / done", "f-t2", 11))
p2 = os.path.abspath(os.path.join(OUT, f"youtrack-inbox-people-{stamp}.svg"))
open(p2, "w").write(svg(W, H, b, title))

print(p1)
print(p2)
