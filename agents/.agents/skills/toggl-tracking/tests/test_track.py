"""Run with python3 -B -m unittest discover -s tests. All network access is simulated."""
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import track as t


class DailyTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.folder = root / "day"
        self.folder.mkdir()
        self.asof = t.instant("2026-03-10T12:06:14+01:00")
        self.ctx = patch.multiple(t, ROOT=root, now=lambda: self.asof)
        self.ctx.start()
        self.addCleanup(self.ctx.stop)
        self.writes = []
        saved = dict(id=11, description="existing", start="2026-03-10T08:03:21+01:00",
                     stop="2026-03-10T09:05:12+01:00", project_id=22, task_id=33, billable=True,
                     task_name="Dev", project_name="Website Maintenance", workspace_id=t.WORKSPACE)
        dummy = dict(saved, id=12, client_name="Z_Unknown", description="dummy",
                     start=saved["stop"], stop="2026-03-10T10:06:11+01:00")
        self.live = [saved, dummy]
        self.snap = dict(entries=deepcopy(self.live), busy=[], asof=self.asof.isoformat(),
                         history=[], thread=t.thread())
        self.row = dict(source="missed", like=11, start="10:12:34", end="11:07:18",
                        description="bmwr-402 Check layout", evidence="Browser check & follow-up")
        self.draft = dict(rows=[self.row], next=[dict(minutes=500, project="QA", description="follow-up")],
                          waiting=[dict(id="bmwr-405", action="Review <video>")])

    def api(self, path, method="GET", body=None, **args):
        if method == "GET":
            if path.endswith("current"):
                return next((i for i in self.live if not i["stop"]), None)
            return deepcopy(self.live)
        self.assertTrue((self.folder / "backup.json").exists())
        self.writes.append(method)
        if method == "POST":
            self.live.append(dict(body, id=100 + len(self.writes)))
            return self.live[-1]
        self.assertEqual(method, "PUT")
        item = next(i for i in self.live if path.endswith("/" + str(i["id"])))
        item.update(body)
        return item

    def preview(self, replace=()):
        t.save(self.folder / "snapshot.json", self.snap)
        t.save(self.folder / "draft.json", self.draft)
        with redirect_stdout(StringIO()):
            t.preview(self.folder, True, replace)
        return t.read(t.latest_path())["key"]

    def test_only_latest_in_thread(self):
        key = self.preview()
        first = self.folder
        self.folder = first.parent / "revision"
        self.folder.mkdir()
        self.draft["rows"] = []
        self.preview()
        with self.assertRaisesRegex(ValueError, "Superseded"):
            t.export(self.api, first, key)
        self.assertFalse(self.writes)

    def test_preview_modes(self):
        sofar = t.compile_review(self.snap, self.draft, False)
        full = t.compile_review(self.snap, self.draft, True)
        self.assertEqual([r["kind"] for r in sofar["rows"]], ["Saved", "Missed"])
        self.assertEqual(sum(r["seconds"] for r in full["rows"]), 28800)
        self.assertEqual(sofar["operations"], full["operations"])
        self.assertEqual(full["rows"][-1]["start"], self.snap["asof"])
        self.assertIn("Review &lt;video&gt;", t.render(full))
        self.assertNotIn(">dummy<", t.render(full))
        self.assertNotIn("follow-up</div>", t.render(sofar))

    def test_preserve_and_repeat(self):
        key = self.preview()
        with redirect_stdout(StringIO()):
            t.export(self.api, self.folder, key)
        self.assertEqual(self.live[:2], self.snap["entries"])
        self.assertEqual(t.read(self.folder / "receipt.json"), self.live)
        with self.assertRaises(ValueError):
            t.export(self.api, self.folder, key)
        self.assertEqual(self.writes, ["POST"])

    def test_changed_day_or_draft(self):
        key = self.preview()
        with self.assertRaises(ValueError):
            t.export(self.api, self.folder, "stale")
        self.live[0]["description"] = "modified on another device"
        with self.assertRaisesRegex(ValueError, "Toggl changed"):
            t.export(self.api, self.folder, key)
        self.row["description"] = "edited"
        (self.folder / "draft.json").write_text(t.encode(self.draft))
        with self.assertRaisesRegex(ValueError, "Draft changed"):
            t.export(self.api, self.folder, key)
        self.assertFalse(self.writes)

    def test_running(self):
        self.snap["entries"].append(dict(self.live[0], id=13, start="2026-03-10T11:30:21+01:00", stop=None))
        plan = t.compile_review(self.snap, self.draft, False)
        self.assertEqual(plan["rows"][-1]["kind"], "Running")
        self.assertEqual(plan["rows"][-1]["seconds"], 2153)
        self.assertEqual(len(plan["operations"]), 1)

    def test_no_new_time_over_placeholders_or_actuals(self):
        self.row.update(start="09:07:18")
        self.assertFalse(t.compile_review(self.snap, self.draft, False)["operations"])
        self.row.update(start="08:05:00", end="09:01:00")
        with self.assertRaisesRegex(ValueError, "Overlapping"):
            t.compile_review(self.snap, self.draft, False)
        self.row.update(start="11:45:00", end="12:08:00")
        with self.assertRaisesRegex(ValueError, "elapsed"):
            t.compile_review(self.snap, self.draft, False)

    def test_explicit_split(self):
        self.row.update(source=12, start="09:05:12", end="09:41:31")
        self.draft["rows"].append(dict(self.row, start="09:41:31", end="10:06:11"))
        with self.assertRaisesRegex(ValueError, "protected"):
            t.compile_review(self.snap, self.draft, False)
        key = self.preview([12])
        with redirect_stdout(StringIO()):
            t.export(self.api, self.folder, key)
        self.assertEqual(self.writes, ["PUT", "POST"])
        self.assertEqual(self.live[0], self.snap["entries"][0])
        self.assertEqual(self.live[1]["stop"], self.live[2]["start"])

    def test_timeout_not_retried(self):
        key = self.preview()
        def fail(*args, **kwargs):
            result = self.api(*args, **kwargs)
            if self.writes:
                raise TimeoutError()
            return result
        with self.assertRaises(TimeoutError):
            t.export(fail, self.folder, key)
        with self.assertRaisesRegex(ValueError, "Already attempted"):
            t.export(self.api, self.folder, key)
        self.assertEqual(self.writes, ["POST"])

    def test_running_placeholder_and_other_workspace(self):
        dummy = dict(self.live[1], stop=None)
        other = dict(self.live[0], id=14, workspace_id=234, description="private")
        def fake(path, **args):
            return {"data": dummy} if path.endswith("current") else [other, self.live[1]]
        day, _ = t.collect(fake, self.asof)
        self.assertEqual(day["entries"], [dummy])
        self.assertNotIn("private", t.encode(day))
        plan = t.compile_review(dict(self.snap, **day), {}, False)
        self.assertEqual(plan["rows"], [])
        self.assertEqual(plan["operations"], [])

    def test_overlapping_saved_entries_remain_readable(self):
        self.snap["entries"].append(dict(self.live[0], id=16))
        plan = t.compile_review(self.snap, {}, False)
        self.assertEqual(len(plan["rows"]), 2)
        self.assertTrue(any("overlap" in line for line in plan["notes"]))
        self.assertFalse(plan["operations"])

    def test_future_never_exported_even_after_time_passes(self):
        self.draft["rows"] = []
        key = self.preview()
        self.asof += t.timedelta(hours=7)
        with redirect_stdout(StringIO()):
            t.export(self.api, self.folder, key)
        self.assertFalse(self.writes)

    def test_native_cli_transport(self):
        with patch.object(t.subprocess, "run") as call:
            call.return_value = t.subprocess.CompletedProcess([], 0, stdout='{"id":42}')
            self.assertEqual(t.Toggl()(t.ENDPOINT + "/42", "PUT", {"description":"edit"}), {"id":42})
            self.assertEqual(call.call_args.args[0][1:], ["update", "42", "--apply"])
            self.assertIn(str(t.WORKSPACE), call.call_args.kwargs["input"])

    def test_new_task_from_catalog(self):
        self.snap["catalog"] = {"22/34":dict(self.live[0], task_id=34, task_name="Review")}
        self.row["like"] = "22/34"
        plan = t.compile_review(self.snap, self.draft, False)
        self.assertEqual(plan["operations"][0]["body"]["task_id"], 34)
