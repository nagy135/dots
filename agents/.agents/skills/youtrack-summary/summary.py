#!/usr/bin/env python3
"""Collect what this computer pushed in a time range and render it per YouTrack task.

Two subcommands, run in order by the youtrack-summary skill:

  summary.py collect --since 2026-12-14 --until 2026-12-15 > data.json
      Scans local git repositories and prints JSON. Pushes come from the
      remote-tracking reflogs ("update by push"), which git writes for every
      push made from this machine. A push to an existing branch counts old..new
      minus what a base branch (main, master, develop) already had,
      so merging or rebasing develop into a feature branch adds nothing. A new
      branch counts what no other remote ref had. Commits made in the range but missing from
      those pushes (unpushed, pushed later, or a pruned remote branch took
      the push record with it) come from the local HEAD reflogs. Only the
      user's own commits are kept. "ids" lists every YouTrack ID candidate.

  summary.py render data.json titles.json [--threads threads.json] [--tasks-only]
      titles.json maps each candidate ID to its issue summary, or to null when
      YouTrack does not know the ID. threads.json lists the T3 Code threads
      active in the range ({link, task, repo, branch, worktree, time, kind,
      deploys}); a thread without a task is kept only with a repo. Prints the
      final Markdown in three sections: Deployed, Worked on, Only asked about.

Only work repositories are scanned: those whose main checkout lies in
~/Code/sensory-minds (YOUTRACK_SUMMARY_WORK_ROOT); T3 worktrees of them count.

--since/--until take YYYY-MM-DD or YYYY-MM-DDTHH:MM in local time; until is
exclusive. Roots default to ~/Code/sensory-minds ~/.t3/worktrees and can be
overridden by --root (repeatable) or YOUTRACK_SUMMARY_ROOTS (colon list).
"""

import argparse
import json
import os
import re
import subprocess
import sys
from collections import defaultdict
from datetime import datetime

ZERO = "0" * 40
ID_RE = re.compile(r"(?<![A-Za-z0-9_])([A-Za-z][A-Za-z0-9_]*-\d+)(?![A-Za-z0-9_])")
NOT_IDS = re.compile(r"^(utf|sha|iso|rfc|http|https|tls|ssl|md|v|x|win|amd|arm|es|ecma|node|step|part|phase|round|item|chore|fix|feat|test|issue|ticket|day|week|pr|mr|stg|prod|vm|staging)-\d+$", re.I)
WORK_ROOT = os.path.expanduser(os.environ.get("YOUTRACK_SUMMARY_WORK_ROOT", "~/Code/sensory-minds"))
SKIP_DIRS = {"node_modules", ".build", ".next", "dist", "build", "vendor", ".cache", "Library", ".venv", "venv", "target", ".turbo", ".pnpm-store"}
DEFAULT_ROOTS = [WORK_ROOT, "~/.t3/worktrees"]  # T3 worktrees count when their main checkout is in WORK_ROOT
YOUTRACK_URL = "https://agile.sensory-minds.com/issue/{}"
MAX_COMMITS_PER_PUSH = 300
# branches feature work starts from; staging and production take merges from feature branches, so they are not one
INTEGRATION_RE = re.compile(r"^(main|master|develop|development|dev)$")


def git(gdir, *args, stdin=None):
    r = subprocess.run(["git", "--git-dir", gdir, *args], input=stdin, capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else ""


def parse_time(s):
    for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt).astimezone()
        except ValueError:
            pass
    sys.exit(f"bad time: {s!r} (use YYYY-MM-DD or YYYY-MM-DDTHH:MM)")


def find_repos(roots, since_ts):
    """Return ({common_git_dir: main_path} for every repo, set of those with reflog activity since since_ts)."""
    found = {}
    for root in roots:
        root = os.path.expanduser(root)
        if not os.path.isdir(root):
            continue
        base_depth = root.rstrip("/").count("/")
        for cur, dirs, files in os.walk(root):
            if cur.count("/") - base_depth >= 5:
                dirs[:] = []
            if ".git" in dirs or ".git" in files:
                gd = subprocess.run(["git", "-C", cur, "rev-parse", "--path-format=absolute", "--git-common-dir"],
                                    capture_output=True, text=True).stdout.strip()
                if gd and gd not in found:
                    found[gd] = os.path.dirname(gd) if gd.endswith("/.git") else cur
                dirs[:] = []  # don't walk a repo's working tree; group folders like sensory-minds/ are not repos
                continue
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith(".")]
    active = set()
    for gd in found:
        logs = os.path.join(gd, "logs")
        newest = 0
        for cur, _, files in os.walk(logs):
            for f in files:
                newest = max(newest, os.path.getmtime(os.path.join(cur, f)))
        for cur, _, files in os.walk(os.path.join(gd, "worktrees")):
            if os.path.basename(cur) == "logs" and "HEAD" in files:
                newest = max(newest, os.path.getmtime(os.path.join(cur, "HEAD")))
        if newest >= since_ts:
            active.add(gd)
    return found, active


def worktrees(gd):
    out = git(gd, "worktree", "list", "--porcelain")
    return [l[9:] for l in out.splitlines() if l.startswith("worktree ")]


def read_reflog(path):
    out = []
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                head, _, msg = line.rstrip("\n").partition("\t")
                m = re.match(r"^([0-9a-f]{40}) ([0-9a-f]{40}) .*> (\d+) [+-]\d{4}$", head)
                if m:
                    out.append((m.group(1), m.group(2), int(m.group(3)), msg))
    except OSError:
        pass
    return out


def identities(gdir):
    names, emails = set(), set()
    for key, bucket in (("user.name", names), ("user.email", emails)):
        for v in git(gdir, "config", "--get-all", key).splitlines():
            if v.strip():
                bucket.add(v.strip().lower())
    return names, emails


def commit_info(gdir, shas):
    info = {}
    shas = list(dict.fromkeys(shas))
    for i in range(0, len(shas), 500):
        out = git(gdir, "log", "--no-walk=unsorted", "--stdin",
                  "--format=%H%x1f%P%x1f%an%x1f%ae%x1f%ct%x1f%s%x1f%b%x1e", stdin="\n".join(shas[i:i + 500]) + "\n")
        for rec in out.split("\x1e"):
            rec = rec.strip("\n")
            if not rec:
                continue
            h, p, an, ae, ct, s, b = (rec.split("\x1f") + [""] * 7)[:7]
            info[h] = {"parents": p.split(), "author": an, "email": ae, "ctime": int(ct or 0), "subject": s, "body": b}
    return info


def extract_ids(*texts):
    for t in texts:
        ids = [m.upper() for m in ID_RE.findall(t or "") if not NOT_IDS.match(m)]
        if ids:
            return list(dict.fromkeys(ids))
    return []


def collect(args):
    since, until = parse_time(args.since), parse_time(args.until)
    s_ts, u_ts = int(since.timestamp()), int(until.timestamp())
    roots = args.root or [r for r in os.environ.get("YOUTRACK_SUMMARY_ROOTS", "").split(":") if r] or DEFAULT_ROOTS
    found, active = find_repos(roots, s_ts)
    work = WORK_ROOT.rstrip("/") + "/"
    qualified = {gd: path for gd, path in found.items() if (path.rstrip("/") + "/").startswith(work)}
    all_names, all_emails = set(), set()
    for gd in qualified:
        n, e = identities(gd)
        all_names |= n
        all_emails |= e

    result = {"since": since.isoformat(), "until": until.isoformat(), "roots": roots, "work_root": WORK_ROOT,
              "work_folders": sorted(d for d in os.listdir(WORK_ROOT) if os.path.isdir(os.path.join(WORK_ROOT, d))
                                     and not d.startswith(".")) if os.path.isdir(WORK_ROOT) else [],
              "qualified_repos": [{"name": os.path.basename(p.rstrip("/")), "path": p, "worktrees": worktrees(gd)}
                                  for gd, p in sorted(qualified.items(), key=lambda kv: kv[1])],
              "repos": [], "ids": []}
    all_ids = set()
    for gd, path in sorted(qualified.items(), key=lambda kv: kv[1]):
        if gd not in active:
            continue
        repo = scan_repo(gd, path, s_ts, u_ts, all_names, all_emails)
        if repo["commits"]:
            result["repos"].append(repo)
            for c in repo["commits"]:
                all_ids.update(c["ids"])
    result["dirty"] = []
    for gd, path in sorted(qualified.items(), key=lambda kv: kv[1]):
        for d in dirty_worktrees(gd, path, s_ts, u_ts):
            result["dirty"].append(d)
            all_ids.update(d["ids"])
    result["ids"] = sorted(all_ids)
    json.dump(result, sys.stdout, indent=1, ensure_ascii=False)
    print()


def dirty_worktrees(gd, path, s_ts, u_ts):
    """Uncommitted changes, per worktree, in files last modified inside the range.

    Read-only: --no-optional-locks keeps git status from refreshing the index.
    Deleted files have no mtime, so only edited and new files can date a change."""
    out = []
    for wt in worktrees(gd):
        if not os.path.isdir(wt):
            continue
        r = subprocess.run(["git", "--no-optional-locks", "-C", wt, "status", "--porcelain=v1", "-z",
                            "--untracked-files=all", "--no-renames"], capture_output=True, text=True)
        if r.returncode != 0:
            continue
        n, newest = 0, 0
        for entry in r.stdout.split("\0")[:5000]:
            if len(entry) < 4:
                continue
            try:
                mt = os.lstat(os.path.join(wt, entry[3:])).st_mtime
            except OSError:
                continue
            if s_ts <= mt < u_ts:
                n += 1
                newest = max(newest, mt)
        if not n:
            continue
        branch = subprocess.run(["git", "-C", wt, "rev-parse", "--abbrev-ref", "HEAD"],
                                capture_output=True, text=True).stdout.strip() or "detached"
        out.append({"repo": os.path.basename(path.rstrip("/")), "worktree": wt, "branch": branch,
                    "main_checkout": os.path.realpath(wt) == os.path.realpath(path),
                    "files": n, "time": int(newest), "ids": extract_ids(branch)})
    return out


def scan_repo(gd, path, s_ts, u_ts, my_names, my_emails):
    # 1. Remote-tracking reflogs: timeline per ref.
    rlogs = os.path.join(gd, "logs", "refs", "remotes")
    timeline = {}
    for cur, _, files in os.walk(rlogs):
        for f in files:
            full = os.path.join(cur, f)
            ref = os.path.relpath(full, rlogs)
            if ref.endswith("/HEAD"):
                continue
            timeline[ref] = read_reflog(full)

    remote_now = {}
    for line in git(gd, "for-each-ref", "--format=%(objectname) %(refname)", "refs/remotes").splitlines():
        sha, _, name = line.partition(" ")
        remote_now[name.removeprefix("refs/remotes/")] = sha

    def value_before(ref, ts):
        if not timeline.get(ref):
            return remote_now.get(ref)  # reflog expired: the ref has not moved for a long time
        val = None
        for old, new, t, _ in timeline[ref]:
            if t < ts:
                val = new
            else:
                break
        return val if val and val != ZERO else None

    known = {}

    def exists_many(shas):
        todo = [x for x in dict.fromkeys(shas) if x not in known]
        if todo:
            out = git(gd, "cat-file", "--batch-check=%(objectname) %(objecttype)", stdin="\n".join(todo) + "\n")
            for line in out.splitlines():
                parts = line.split()
                if len(parts) == 2:
                    known[parts[0]] = parts[1] == "commit"
            for x in todo:
                known.setdefault(x, False)

    def exists(sha):
        exists_many([sha])
        return known[sha]

    def pushed_set(ref, old, new, ts):
        refs = (set(timeline) | set(remote_now)) - {ref}
        if old != ZERO and exists(old):
            # an existing branch: old..new, minus what a base branch already had, so merging
            # or rebasing develop into a feature branch does not re-report develop's commits
            refs = {r for r in refs if INTEGRATION_RE.match(r.split("/", 1)[-1])}
            excl = [old]
        else:
            # a new branch: everything not on another remote ref just before the push
            excl = []
        excl += [v for r in refs if not r.endswith("/HEAD") and (v := value_before(r, ts)) and exists(v)]
        return git(gd, "rev-list", f"--max-count={MAX_COMMITS_PER_PUSH}", new, "--not", *excl).split()

    pushes_in, pushes_after = [], []
    for ref, entries in timeline.items():
        exists_many([v for e in entries for v in e[:2] if v != ZERO and e[2] >= s_ts - 86400 * 60])
        for old, new, ts, msg in entries:
            if msg != "update by push" or new == ZERO or ts < s_ts or not exists(new):
                continue
            if s_ts <= ts < u_ts:
                pushes_in.append((ts, ref, old, new))
            elif ts >= u_ts:
                pushes_after.append((ts, ref, old, new))
    pushes_in.sort()
    pushes_after.sort()

    push_revs = [(ts, ref, pushed_set(ref, old, new, ts)) for ts, ref, old, new in pushes_in]

    # 2. Local commits in range from HEAD reflogs (main + every worktree), with branch tracking.
    head_logs = [os.path.join(gd, "logs", "HEAD")]
    wt_dir = os.path.join(gd, "worktrees")
    if os.path.isdir(wt_dir):
        head_logs += [os.path.join(wt_dir, w, "logs", "HEAD") for w in os.listdir(wt_dir)]
    branch_of = {}
    hlogs = os.path.join(gd, "logs", "refs", "heads")
    for cur, _, files in os.walk(hlogs):
        for f in files:
            br = os.path.relpath(os.path.join(cur, f), hlogs)
            for old, new, ts, msg in read_reflog(os.path.join(cur, f)):
                if s_ts <= ts < u_ts and msg.startswith(("commit", "cherry-pick", "revert")):
                    branch_of.setdefault(new, br)
    local = {}
    for hl in head_logs:
        current = None
        for old, new, ts, msg in read_reflog(hl):
            m = re.match(r"checkout: moving from .* to (.+)$", msg)
            if m:
                current = m.group(1)
                continue
            if s_ts <= ts < u_ts and msg.startswith(("commit", "cherry-pick", "revert")):
                br = branch_of.get(new) or (current if current and not re.fullmatch(r"[0-9a-f]{7,40}", current) else "detached")
                local.setdefault(new, (ts, br))
    for sha, br in branch_of.items():
        if sha not in local:
            local[sha] = (0, br)

    shas = {s for _, _, revs in push_revs for s in revs} | set(local)
    info = commit_info(gd, shas)

    def mine(c):
        return c["email"].lower() in my_emails or c["author"].lower() in my_names

    # 3. Build commit records from pushes.
    commits = {}
    others = 0
    for ts, ref, revs in push_revs:
        branch = ref.split("/", 1)[1] if ref.startswith("origin/") else ref
        own = [s for s in revs if s in info and mine(info[s])]
        others += len([s for s in revs if s in info and not mine(info[s])])
        non_merge = [s for s in own if len(info[s]["parents"]) < 2]
        for s in non_merge:
            c = commits.setdefault(s, {"sha": s, "time": ts, "status": "pushed", "branches": {}})
            c["time"] = min(c["time"], ts)
            c["branches"].setdefault(branch, ts)

    # 4. Local commits not covered by an in-range push.
    pending = [s for s in local if s not in commits and s in info and mine(info[s]) and len(info[s]["parents"]) < 2]
    if pending:
        reachable = set(git(gd, "rev-list", "--branches", "--remotes", f"--since={s_ts - 86400 * 2}").split())
        on_remote = set(git(gd, "rev-list", "--remotes", f"--since={s_ts - 86400 * 2}").split())
        pushed_subjects = {info[s]["subject"] for s in commits}
        later = {}
        if any(s in on_remote for s in pending):
            for ts, ref, old, new in pushes_after:
                for s in pushed_set(ref, old, new, ts):
                    later.setdefault(s, ts)
        for s in pending:
            if s not in reachable or info[s]["subject"] in pushed_subjects:
                continue  # amended/rebased away, or the same change was pushed under another sha
            ts, br = local[s]
            if s in later:
                status = "pushed later " + datetime.fromtimestamp(later[s]).astimezone().strftime("%a %d %b %H:%M")
            elif s in on_remote:
                status = "pushed, no push record"
            else:
                status = "not pushed"
            commits[s] = {"sha": s, "time": ts or info[s]["ctime"], "status": status, "branches": {br: ts or info[s]["ctime"]}}

    out = []
    for s, c in commits.items():
        i = info[s]
        c.update(subject=i["subject"], merge=len(i["parents"]) > 1,
                 ids=extract_ids(i["subject"], i["body"], " ".join(sorted(c["branches"], key=c["branches"].get))))
        c["branches"] = sorted(([b, t] for b, t in c["branches"].items()), key=lambda bt: bt[1])
        out.append(c)
    out.sort(key=lambda c: c["time"])
    remote = git(gd, "remote", "get-url", "origin").strip()
    return {"name": os.path.basename(path.rstrip("/")), "path": path, "remote": remote,
            "commits": out, "others_commits_in_pushes": others}


ENV_BRANCH_RE = re.compile(r"^(staging|stage|stg|test|testing|qa|uat|preprod|pre-prod|production|prod|live)$", re.I)


def env_rank(env):
    e = env.strip("`").lower()
    if e.startswith("prod") or e in ("live", "production"):
        return 0
    if e.startswith(("stag", "stg", "preprod", "pre-prod", "uat")):
        return 1
    return 2


def render(args):
    data = json.load(open(args.data))
    titles = {k.upper(): v for k, v in json.load(open(args.titles)).items()}
    threads = json.load(open(args.threads)) if args.threads else []
    work = set(data.get("work_folders", [])) | {r["name"] for r in data["qualified_repos"]}
    # ("task", ID), ("repo", name) or ("repo-asked", name) -> {"time", "repos", "commits", "dirty", "threads", "kinds"}
    groups = {}
    deploys = {}  # (env, repo, task or None) -> {"time", "what": [..], "links": [..]}

    def group(key, ts):
        g = groups.setdefault(key, {"time": ts, "repos": defaultdict(int), "commits": {}, "dirty": [],
                                    "threads": [], "kinds": set()})
        g["time"] = min(g["time"], ts)
        return g

    def add_deploy(env, repo, tid, what, ts, link=None):
        if args.tasks_only and not tid:
            return
        d = deploys.setdefault((env, repo, tid), {"time": ts, "what": [], "links": []})
        d["time"] = min(d["time"], ts)
        if what and what not in d["what"]:
            d["what"].append(what)
        if link and link not in d["links"]:
            d["links"].append(link)

    branch_task = {}  # (repo, branch) -> task, from commits
    for repo in data["repos"]:
        for c in repo["commits"]:
            tid = next((i for i in c["ids"] if titles.get(i)), None)
            if args.tasks_only and not tid:
                continue
            g = group(("task", tid) if tid else ("repo", repo["name"]), c["time"])
            g["repos"][repo["name"]] += 1
            line = g["commits"].setdefault((repo["name"], c["subject"]), {"branches": {}, "status": set(), "time": c["time"]})
            line["time"] = min(line["time"], c["time"])
            for b, t in c["branches"]:
                line["branches"][b] = min(t, line["branches"].get(b, t))
                if tid:
                    branch_task.setdefault((repo["name"], b), tid)
                if c["status"] == "pushed" and ENV_BRANCH_RE.match(b):
                    add_deploy(b, repo["name"], tid, c["subject"], t)
            line["status"].add(c["status"])

    worktree_task = {}  # worktree path -> task, from threads
    for t in threads:
        ts = datetime.fromisoformat(t["time"].replace("Z", "+00:00")).timestamp() if t.get("time") else 0
        repo, branch = t.get("repo"), t.get("branch")
        if repo not in work:
            continue  # only work in ~/Code/sensory-minds counts
        tid = (t.get("task") or "").upper() or None
        if not titles.get(tid or ""):
            tid = next((i.upper() for i in ID_RE.findall(branch or "") if titles.get(i.upper())), None) \
                or branch_task.get((repo, branch))
        kind = "asked" if t.get("kind") == "asked" else "changed"
        if tid:
            key = ("task", tid)
            if t.get("worktree"):
                worktree_task.setdefault(os.path.realpath(t["worktree"]), tid)
        elif not args.tasks_only:
            key = ("repo", repo) if kind == "changed" else ("repo-asked", repo)
        else:
            continue
        g = group(key, ts)
        g["kinds"].add(kind)
        if repo:
            g["repos"][repo] += 2  # the thread's repo is where the task was worked on
        if t["link"] not in [x["link"] for x in g["threads"]]:
            g["threads"].append({"link": t["link"], "time": ts})
        for d in t.get("deploys") or []:
            dtid = (d.get("task") or "").upper() or None
            add_deploy(d["env"], repo, dtid if titles.get(dtid or "") else tid, d.get("what"), ts, t["link"])

    for d in data.get("dirty", []):
        if d["repo"] not in work:
            continue
        tid = next((i for i in d["ids"] if titles.get(i)), None) or worktree_task.get(os.path.realpath(d["worktree"]))
        if args.tasks_only and not tid:
            continue
        g = group(("task", tid) if tid else ("repo", d["repo"]), d["time"])
        g["repos"][d["repo"]] += 1
        g["dirty"].append(d)

    def fmt(key, line, show_repo):
        status = sorted(s for s in line["status"] if s != "pushed") if "pushed" not in line["status"] else []
        suffix = f" _({', '.join(status)})_" if status else ""
        repo = f" ({key[0]})" if show_repo else ""
        branches = sorted(line["branches"], key=line["branches"].get)
        return f"  - {' → '.join(f'`{b}`' for b in branches)}{repo}: {key[1]}{suffix}"

    def fmt_dirty(d, show_repo):
        where = "main checkout" if d["main_checkout"] else os.path.basename(d["worktree"].rstrip("/"))
        repo = f" ({d['repo']})" if show_repo else ""
        return f"  - `{d['branch']}`{repo}: uncommitted changes in {d['files']} file{'s' * (d['files'] != 1)} _({where})_"

    since = datetime.fromisoformat(data["since"])
    until = datetime.fromisoformat(data["until"])
    if (until - since).total_seconds() == 86400 and since.hour == since.minute == 0:
        label = since.strftime("%a %d %b %Y")
    else:
        midnight = until.hour == until.minute == 0
        end = datetime.fromtimestamp(until.timestamp() - 60).astimezone() if midnight else until
        f = "%a %d %b" if since.hour == since.minute == 0 and midnight else "%a %d %b %H:%M"
        label = f"{since.strftime(f)} – {end.strftime(f)} {end.year}"
    n_tasks = sum(1 for k in groups if k[0] == "task")
    n_commits = sum(len(g["commits"]) for g in groups.values())
    n_threads = sum(len(g["threads"]) for g in groups.values())
    plural = lambda n, w: f"{n} {w}{'s' * (n != 1)}"
    print(f"**What you did — {label}** · {plural(n_tasks, 'task')} · {plural(n_threads, 'thread')} · "
          f"{plural(n_commits, 'commit')} · {plural(len(deploys), 'deployment')}\n")
    if not groups and not deploys:
        print("Nothing found: no task threads and no commits in repositories that use YouTrack IDs.")
        return

    def changed(g):
        return bool(g["commits"] or g["dirty"] or "changed" in g["kinds"])

    def task_label(tid):
        return f"**{tid} — {titles[tid]}**"

    if deploys:
        print("### Deployed\n")
        for (env, repo, tid), d in sorted(deploys.items(), key=lambda kv: (env_rank(kv[0][0]), kv[0][0].lower(), kv[1]["time"])):
            what = "; ".join(d["what"])
            subject = task_label(tid) if tid else "**No YouTrack task**"
            tail = (f": {what}" if what else "") + (f" · {', '.join(d['links'])}" if d["links"] else "")
            print(f"- **{env.strip('`')}** · **{repo}** · {subject}{tail}")
        print()

    # Group by repository: each task belongs to the repo with most of its threads and commits.
    # Repos with the most tasks come first; inside a repo, tasks by first activity, untasked work last.
    def primary(kv):
        (kind, name), g = kv
        return name if kind != "task" else min(g["repos"], key=lambda r: (-g["repos"][r], r.lower())) if g["repos"] else ""

    def print_groups(items):
        by_repo = defaultdict(list)
        for kv in items:
            by_repo[primary(kv)].append(kv)
        repo_order = sorted(by_repo, key=lambda r: (-sum(1 for (k, _), _ in by_repo[r] if k == "task"),
                                                     min(g["time"] for _, g in by_repo[r]), r))
        for repo in repo_order:
            for (kind, name), g in sorted(by_repo[repo], key=lambda kv: (kv[0][0] != "task", kv[1]["time"])):
                others = sorted((r for r in g["repos"] if r != repo), key=lambda r: -g["repos"][r])
                label = f"**{repo}**" + (f" (+ {', '.join(others)})" if others else "") if repo else "**(no repo)**"
                print(f"- {label} · " + (f"{task_label(name)} · {YOUTRACK_URL.format(name)}" if kind == "task"
                                         else "**No YouTrack task**"))
                for t in sorted(g["threads"], key=lambda x: x["time"]):
                    print(f"  - thread: {t['link']}")
                multi = len({k[0] for k in g["commits"]} | {d["repo"] for d in g["dirty"]}) > 1
                for key, line in sorted(g["commits"].items(), key=lambda kv: kv[1]["time"]):
                    print(fmt(key, line, multi))
                for d in sorted(g["dirty"], key=lambda d: d["time"]):
                    print(fmt_dirty(d, multi))

    worked = [kv for kv in groups.items() if changed(kv[1])]
    asked = [kv for kv in groups.items() if not changed(kv[1])]
    if worked:
        print("### Worked on\n")
        print_groups(worked)
        print()
    if asked:
        print("### Only asked about\n")
        print_groups(asked)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("collect")
    c.add_argument("--since", required=True)
    c.add_argument("--until", required=True)
    c.add_argument("--root", action="append")
    r = sub.add_parser("render")
    r.add_argument("data")
    r.add_argument("titles")
    r.add_argument("--threads", help="JSON list of T3 threads: link, task, repo, branch, time")
    r.add_argument("--tasks-only", action="store_true", help="omit everything without a YouTrack task")
    args = ap.parse_args()
    collect(args) if args.cmd == "collect" else render(args)


if __name__ == "__main__":
    main()
