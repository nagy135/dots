import json
import random
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import production


class ProductionTest(unittest.TestCase):
    def test_base_weights(self):
        with patch.object(random, "choices", wraps=random.choices) as draw:
            production.pick([])
        names = draw.call_args.args[0]
        self.assertEqual(dict(zip(names, draw.call_args.kwargs["weights"])), {
            "classic_bratislava": 30, "dark_street": 15, "fast_aggressive": 15,
            "old_school_funk": 15, "modern_bratislava": 15, "cinematic": 10,
        })

    def test_rotation(self):
        recent = []
        seen = set()
        with patch.object(production, "random", random.Random(42)):
            for _ in range(1000):
                plan = production.pick(recent)
                name = plan["beat_style"]
                seen.add(name)
                beat = production.BEATS[name]
                self.assertTrue(beat.low <= plan["target_bpm"] <= beat.high)
                self.assertIn(plan["lead_instrument"], beat.leads)
                self.assertCountEqual(plan["mc_order"], production.MCS)
                if recent:
                    for key in ("beat_style", "lead_instrument", "chorus_style", "arrangement"):
                        self.assertNotEqual(plan[key], recent[0][key])
                    self.assertNotEqual(plan["mc_order"][0], recent[0]["mc_order"][0])
                window = [plan, *recent]
                if len(window) == 5:
                    tempos = [p["target_bpm"] for p in window]
                    self.assertLess(min(tempos), 90)
                    self.assertGreaterEqual(max(tempos), 100)
                recent = window[:4]
        self.assertEqual(seen, set(production.BEATS))

    def test_overrides_win_over_rotation(self):
        recent = [production.pick([], style="dark_street")] * 4
        plan = production.pick(recent, style="dark_street", bpm=86, hook="rapped")
        self.assertEqual(plan["beat_style"], "dark_street")
        self.assertEqual(plan["target_bpm"], 86)
        self.assertEqual(plan["chorus_style"], "rapped")
        self.assertEqual(production.pick(recent, bpm=98)["beat_style"], "old_school_funk")
        self.assertEqual(production.pick(recent, style="cinematic")["beat_style"], "cinematic")
        self.assertEqual(production.pick(recent)["beat_style"], "fast_aggressive")

    def test_history_and_retry(self):
        with TemporaryDirectory() as root:
            def episode(name, record):
                folder = Path(root) / name
                folder.mkdir()
                (folder / "run.json").write_text(json.dumps(record))
                return folder

            episode("01", {"clip_id": "old"})
            episode("02", {"clip_id": "test", "production": {
                "trial": True, "beat_style": "fast and aggressive Bratislava crew rap",
                "target_bpm": 102,
            }})
            episode("03", {"production": production.pick([])})
            folder = episode("04", {"mode": "create", "title": "Čísla"})
            episode("05", {"clip_id": "later", "production": production.pick([])})
            recent = production.recent_runs(folder)
            self.assertEqual([p["beat_style"] for p in recent], ["fast_aggressive"])
            plan = production.plan_run(folder)
            self.assertNotEqual(plan["beat_style"], "fast_aggressive")
            self.assertEqual(production.plan_run(folder, bpm=102), plan)
            self.assertEqual(json.loads((folder / "run.json").read_text()),
                             {"mode": "create", "title": "Čísla", "production": plan})
            with self.assertRaises(ValueError):
                production.plan_run(Path(root) / "01")


if __name__ == "__main__":
    unittest.main()
