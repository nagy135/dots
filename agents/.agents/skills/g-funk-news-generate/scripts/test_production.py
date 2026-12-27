import json
import random
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import production


class ProductionTest(unittest.TestCase):
    def test_rotation(self):
        recent = []
        seen = set()
        with patch.object(production, "random", random.Random(42)):
            for _ in range(1000):
                plan = production.pick(recent)
                style = production.STYLES[plan["style"]]
                seen.add(plan["style"])
                self.assertTrue(style.low <= plan["target_bpm"] <= style.high)
                self.assertIn(plan["lead_instrument"], style.leads)
                self.assertNotIn(plan["style"], [p["style"] for p in recent])
                if recent:
                    for key in ("lead_instrument", "hook", "arrangement"):
                        self.assertNotEqual(plan[key], recent[0][key])
                recent = [plan, *recent][:2]
        self.assertEqual(seen, set(production.STYLES))

    def test_overrides_win_over_rotation(self):
        recent = [production.pick([], style="midnight")] * 2
        plan = production.pick(recent, style="midnight", bpm=86, hook="rhythmic")
        self.assertEqual((plan["style"], plan["target_bpm"], plan["hook"]), ("midnight", 86, "rhythmic"))
        self.assertEqual(production.pick(recent, bpm=80)["style"], "midnight")
        self.assertEqual(production.pick(recent, bpm=99)["style"], "plucked_bounce")

    def test_history_and_retry(self):
        with TemporaryDirectory() as root:
            def episode(name, record):
                folder = Path(root) / name
                folder.mkdir()
                (folder / "run.json").write_text(json.dumps(record))
                return folder

            old = episode("01", {"preferred": {"clip_id": "old"}, "generation": {}})
            episode("02", {"preferred": {"clip_id": "new"},
                           "production": production.pick([], style="plucked_bounce")})
            episode("03", {"production": production.pick([], style="midnight")})
            folder = episode("04", {"mode": "create", "title": "Sundown"})
            self.assertEqual([p["style"] for p in production.recent_plans(folder)],
                             ["plucked_bounce", "classic_cruise"])
            plan = production.plan_run(folder)
            self.assertNotIn(plan["style"], ("plucked_bounce", "classic_cruise"))
            self.assertEqual(production.plan_run(folder, bpm=99), plan)
            self.assertEqual(json.loads((folder / "run.json").read_text()),
                             {"mode": "create", "title": "Sundown", "production": plan})
            with self.assertRaises(ValueError):
                production.plan_run(old)


if __name__ == "__main__":
    unittest.main()
