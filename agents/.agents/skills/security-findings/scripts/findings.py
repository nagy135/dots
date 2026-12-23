#!/usr/bin/env python3
"""Print the newest GitLab security scan for the repository in the current directory.

Compares it with the previous scan and with the lockfiles on the scanned branches.
Read-only apart from `git fetch`. Uses the existing glab login.
"""
import io
import json
import re
import subprocess
import sys
import zipfile
from datetime import datetime

SCAN_JOBS = ("dependency-scan", "sast-", "trivy-")
LOCKFILES = ("pnpm-lock.yaml", "package-lock.json", "yarn.lock")


def run(*command):
    result = subprocess.run(command, capture_output=True)
    if result.returncode:
        raise RuntimeError(result.stderr.decode(errors="replace").strip() or f"{command[0]} failed")
    return result.stdout


def api(path):
    return json.loads(run("glab", "api", f"projects/:id/{path}"))


def finding(scanner, severity, name, version, ident, fix, title="", location=""):
    key = (scanner, name, version or "", ident or "no-id")
    return key, {"severity": severity.upper(), "fix": fix or "none", "title": title, "location": location}


def branch_of(filename):
    words = re.split(r"[-_.]", filename.rsplit("/", 1)[-1].removesuffix(".json"))
    return "-".join(w for w in words if w not in ("pnpm", "npm", "yarn", "audit", "semgrep")) or "unknown"


def parse_trivy(data):
    for result in data.get("Results") or []:
        for v in result.get("Vulnerabilities") or []:
            if v["Severity"] in ("HIGH", "CRITICAL"):
                yield finding("container", v["Severity"], v["PkgName"], v["InstalledVersion"], v["VulnerabilityID"],
                              v.get("FixedVersion"), v.get("Title", ""), v.get("PkgPath") or result["Target"])


def parse_advisories(advisories, scanner):
    """pnpm audit and yarn classic audit."""
    for a in advisories:
        if a["severity"] in ("high", "critical"):
            ident = (a.get("cves") or [a.get("github_advisory_id")])[0]
            for version in {f.get("version") for f in a.get("findings") or [{}]}:
                yield finding(scanner, a["severity"], a["module_name"], version, ident, a.get("patched_versions"), a.get("title", ""))


def parse_npm(data, scanner):
    for name, package in data["vulnerabilities"].items():
        for via in package["via"]:
            # A string means "affected through that package", which has its own entry.
            if isinstance(via, dict) and via["severity"] in ("high", "critical"):
                yield finding(scanner, via["severity"], name, None, via["url"].rsplit("/", 1)[-1],
                              f"outside {via['range']}", via["title"])


def parse_semgrep(data, scanner):
    for r in data["results"]:
        if r["extra"]["severity"] == "ERROR":
            path = re.sub(r"^.*/sast-[^/]+/", "", r["path"])
            yield finding(scanner, "ERROR", f"{path}:{r['start']['line']}", None, r["check_id"], None, r["extra"].get("message", ""))


def parse(filename, text):
    """Return (scanner, findings, problem) for one report file."""
    branch = branch_of(filename)
    audit = f"audit/{branch}"
    try:
        data = json.loads(text)
    except ValueError:
        try:
            lines = [json.loads(line) for line in text.splitlines() if line.strip()]
        except ValueError:
            return None, {}, f"{filename}: not readable as JSON"
        if not any(line.get("type") == "auditSummary" for line in lines):
            return None, {}, f"{filename}: unknown report format"
        advisories = [line["data"]["advisory"] for line in lines if line["type"] == "auditAdvisory"]
        return audit, dict(parse_advisories(advisories, audit)), None

    if "ArtifactName" in data:
        return "container", dict(parse_trivy(data)), None
    if "advisories" in data:
        found = dict(parse_advisories(data["advisories"].values(), audit))
        counts = data.get("metadata", {}).get("vulnerabilities", {})
        hidden = counts.get("high", 0) and not any(f["severity"] == "HIGH" for f in found.values())
        return audit, found, f"{filename}: counts {counts['high']} high, but CI left out their details" if hidden else None
    if "auditReportVersion" in data:
        return audit, dict(parse_npm(data, audit)), None
    if "results" in data:
        scanner = f"semgrep/{branch}"
        return scanner, dict(parse_semgrep(data, scanner)), None
    return None, {}, f"{filename}: unknown report format"


def read_scan(pipeline_id):
    """Return ({scanner: findings}, problems, trivy image details)."""
    reports, problems, image = {}, [], None
    for job in api(f"pipelines/{pipeline_id}/jobs?per_page=100"):
        if not job["name"].startswith(SCAN_JOBS):
            continue
        if not job.get("artifacts_file"):
            problems.append(f"{job['name']}: {job['status']}, no results ({job['web_url']})")
            continue
        archive = zipfile.ZipFile(io.BytesIO(run("glab", "api", f"projects/:id/jobs/{job['id']}/artifacts")))
        for name in archive.namelist():
            if not name.endswith(".json"):
                continue
            text = archive.read(name).decode()
            scanner, found, problem = parse(name, text)
            if problem:
                problems.append(problem)
            if scanner:
                reports[scanner] = found
            if scanner == "container":
                data = json.loads(text)
                image = data["ArtifactName"], data.get("Metadata", {}).get("ImageConfig", {}).get("created")
    return reports, problems, image


def is_locked(lockfile, text, name, version):
    """True or False, or None when the lockfile format is not understood."""
    if lockfile == "pnpm-lock.yaml":
        return bool(re.search(rf"^  '?/?{re.escape(name)}[@/]{re.escape(version)}(\(.*\))?'?:", text, re.M))
    if lockfile == "package-lock.json":
        packages = json.loads(text).get("packages")
        if packages is None:
            return None
        return any(path.endswith(f"node_modules/{name}") and p.get("version") == version for path, p in packages.items())
    entry = rf'^"?{re.escape(name)}@[^\n]*:\n  version:? "?{re.escape(version)}"?$'
    return bool(re.search(entry, text, re.M))


def read_lockfiles(branches):
    locks = {}
    for branch in branches:
        for lockfile in LOCKFILES:
            try:
                locks[branch] = lockfile, run("git", "show", f"origin/{branch}:{lockfile}").decode()
                break
            except RuntimeError:
                continue
    return locks


def lock_state(locks, scanner, name, version, location):
    if not version or scanner.startswith("semgrep"):
        return ""
    if scanner == "container" and "node_modules/" not in location:
        return "system package, not from the lockfile"
    states = {b: is_locked(*lock, name, version) for b, lock in locks.items()}
    still = [b for b, s in states.items() if s]
    gone = [b for b, s in states.items() if s is False]
    parts = [f"still locked on {', '.join(still)}"] if still else []
    parts += [f"NOT locked on {', '.join(gone)}"] if gone else []
    return "; ".join(parts) or "lockfile not checked"


def print_image(image, locks):
    name, created = image
    print(f"image: {name}, built {created or 'at an unknown time'}")
    branch = name.rsplit(":", 1)[-1]
    if not created or branch not in locks:
        return
    changed = run("git", "log", "-1", "--format=%cI", f"origin/{branch}", "--", locks[branch][0]).decode().strip()
    built = datetime.fromisoformat(re.sub(r"\.\d+", "", created).replace("Z", "+00:00"))
    if datetime.fromisoformat(changed) <= built:
        return
    print(f"  STALE IMAGE: {locks[branch][0]} on {branch} changed later, at {changed}")
    latest = api(f"pipelines?ref={branch}&per_page=1")
    if latest:
        print(f"  latest {branch} pipeline: {latest[0]['status']} {latest[0]['web_url']}")
        for job in api(f"pipelines/{latest[0]['id']}/jobs?per_page=100"):
            if job["status"] == "failed":
                print(f"    failed job: {job['name']} {job['web_url']}")


def print_findings(title, rows, locks):
    print(f"\n{title} ({len(rows)})")
    for (scanner, name, version, ident), f in sorted(rows):
        print(f"  {f['severity']} {name}{'@' + version if version else ''} {ident} [{scanner}] fixed: {f['fix']}")
        for detail in (f["title"][:200], f["location"], lock_state(locks, scanner, name, version, f["location"])):
            if detail:
                print(f"      {detail}")


def main():
    pipelines = api("pipelines?source=schedule&ref=security&per_page=2")
    if not pipelines:
        sys.exit("No scheduled security scan found for this repository.")
    try:
        run("git", "fetch", "--quiet", "origin")
    except RuntimeError as error:
        print(f"WARNING: git fetch failed, branch comparison may be outdated: {error}")

    reports, problems, image = read_scan(pipelines[0]["id"])
    previous, old_problems = read_scan(pipelines[1]["id"])[:2] if len(pipelines) > 1 else ({}, [])

    branches = {scanner.split("/", 1)[1] for scanner in reports if "/" in scanner}
    if image:
        branches.add(image[0].rsplit(":", 1)[-1])
    locks = read_lockfiles(sorted(branches))

    print(f"scan: {pipelines[0]['created_at']} {pipelines[0]['web_url']}")
    if previous:
        print(f"compared with: {pipelines[1]['created_at']}")
    if image:
        print_image(image, locks)
    print(f"reports read: {', '.join(sorted(reports)) or 'none'}")
    for problem in problems:
        print(f"INCOMPLETE: {problem}")
    for problem in old_problems:
        if problem not in problems:
            print(f"INCOMPLETE in previous scan: {problem}")

    new, still_open, unknown = [], [], []
    for scanner, found in reports.items():
        for key, details in found.items():
            target = unknown if scanner not in previous else still_open if key in previous[scanner] else new
            target.append((key, details))
    gone = [(k, d) for s, found in previous.items() if s in reports for k, d in found.items() if k not in reports[s]]

    print_findings("NEW", new, locks)
    print_findings("STILL REPORTED", still_open, locks)
    if unknown:
        print_findings("NO PREVIOUS REPORT TO COMPARE", unknown, locks)
    print_findings("GONE", gone, {})


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, OSError, zipfile.BadZipFile) as error:
        sys.exit(f"Could not read the security scan: {error}")
