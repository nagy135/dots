"""Run with python3 -B -m unittest discover -s tests. No network access."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import findings as f

ADVISORY = {"severity": "high", "module_name": "left", "cves": ["CVE-1"], "patched_versions": ">=2",
            "findings": [{"version": "1.0.0"}], "title": "t"}


class ParseTest(unittest.TestCase):
    def test_pnpm(self):
        report = {"advisories": {"1": ADVISORY}, "metadata": {"vulnerabilities": {"high": 1}}}
        scanner, found, problem = f.parse("pnpm-develop-audit.json", json.dumps(report))
        self.assertEqual((scanner, problem), ("audit/develop", None))
        self.assertEqual(list(found), [("audit/develop", "left", "1.0.0", "CVE-1")])

    def test_pnpm_reports_high_issues_left_out_by_ci(self):
        report = {"advisories": {}, "metadata": {"vulnerabilities": {"high": 2}}}
        self.assertIn("counts 2 high", f.parse("pnpm-main-audit.json", json.dumps(report))[2])

    def test_npm_lists_only_the_affected_package(self):
        via = {"severity": "high", "url": "https://github.com/advisories/GHSA-x", "range": "<2", "title": "t"}
        report = {"auditReportVersion": 2, "vulnerabilities": {"left": {"via": [via]}, "parent": {"via": ["left"]}}}
        scanner, found, _ = f.parse("npm-main-audit.json", json.dumps(report))
        self.assertEqual(list(found), [("audit/main", "left", "", "GHSA-x")])

    def test_yarn_classic(self):
        lines = [{"type": "auditAdvisory", "data": {"advisory": ADVISORY}}, {"type": "auditSummary", "data": {}}]
        _, found, problem = f.parse("yarn-main-audit.json", "\n".join(map(json.dumps, lines)))
        self.assertEqual((len(found), problem), (1, None))

    def test_unknown_formats_are_reported(self):
        for text in ("", "{}", "oops", '{"error": {"code": "E"}}'):
            scanner, _, problem = f.parse("npm-main-audit.json", text)
            self.assertIsNone(scanner)
            self.assertTrue(problem)


class LockTest(unittest.TestCase):
    def test_formats(self):
        npm = json.dumps({"packages": {"node_modules/a/node_modules/@s/left": {"version": "1.0.0"}}})
        cases = (("pnpm-lock.yaml", "packages:\n\n  '@s/left@1.0.0':\n    resolution: {}\n"),
                 ("package-lock.json", npm),
                 ("yarn.lock", '"@s/left@^1.0.0":\n  version "1.0.0"\n'),
                 ("yarn.lock", '"@s/left@npm:^1.0.0":\n  version: 1.0.0\n'))
        for lockfile, text in cases:
            with self.subTest(lockfile=lockfile, text=text):
                self.assertTrue(f.is_locked(lockfile, text, "@s/left", "1.0.0"))
                self.assertFalse(f.is_locked(lockfile, text, "@s/left", "1.0"))
                self.assertFalse(f.is_locked(lockfile, text, "left", "1.0.0"))


if __name__ == "__main__":
    unittest.main()
