"""Pick and persist the production for one Rapové novinky episode."""
import argparse
import json
import random
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import NamedTuple


class Beat(NamedTuple):
    weight: int
    low: int
    high: int
    groove: str
    leads: tuple


BEATS = {
    "classic_bratislava": Beat(30, 92, 96, "punchy boom-bap, dry snare, rolling bass",
                              ("minor-key piano", "dusty organ", "muted synth")),
    "dark_street": Beat(15, 84, 89, "spacious drums, heavy sub-bass, tense rests",
                        ("low strings", "minor-key piano", "hollow bells")),
    "fast_aggressive": Beat(15, 100, 106, "syncopated kicks, cracking snare, nimble hats",
                            ("clipped synth stabs", "brass hits", "staccato strings")),
    "old_school_funk": Beat(15, 94, 99, "swinging breaks, syncopated funk bass",
                            ("chopped brass", "wah guitar", "clavinet")),
    "modern_bratislava": Beat(15, 90, 96, "crisp drums, deep 808 bass, airy pads",
                              ("muted synth", "plucked keys", "hollow bells")),
    "cinematic": Beat(10, 86, 92, "heavy percussion, orchestral hits, rising tension",
                      ("low strings", "staccato strings", "brass hits")),
}
HOOKS = ("melodic", "crew_chant", "rapped")
MCS = ("deep", "sharp", "raspy")
ARRANGEMENTS = (
    "Full beat in verse one, bass and drums alone in two, full lead back in three.",
    "Sparse first verse, add the lead in two, open three with two bars of bare drums.",
    "Drop the bass at each verse handoff, bring it back under the second couplet.",
    "Mute the lead under verse two, double the hats in three, layer the final hook.",
)


def recent_runs(folder):
    """Newest first, using creation order even if an old video was published later."""
    recent = []
    for path in sorted(folder.parent.glob("*/run.json"), reverse=True):
        if path.parent.name >= folder.name:
            continue
        try:
            run = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(run, dict) or not run.get("clip_id") or run.get("status") == "failed":
            continue
        plan = run.get("production")
        if not isinstance(plan, dict) or not isinstance(plan.get("target_bpm"), int):
            continue
        # The original faster trial used prose instead of preset names.
        if plan.get("trial") and str(plan.get("beat_style")).startswith("fast and aggressive"):
            plan.update(beat_style="fast_aggressive", chorus_style="crew_chant",
                        lead_instrument="clipped synth stabs", mc_order=["raspy", "deep", "sharp"])
        recent.append(plan)
        if len(recent) == 4:
            break
    return recent


def rotation_tempos(recent):
    tempos = [p["target_bpm"] for p in recent[:4]]
    if len(tempos) == 4 and max(tempos) < 100:
        return range(100, 107)
    if len(tempos) == 4 and min(tempos) >= 90:
        return range(84, 90)
    # Reserve two slots when the last three songs were all mid-tempo.
    if len(tempos) >= 3 and all(90 <= t < 100 for t in tempos[:3]):
        return (*range(84, 90), *range(100, 107))
    return range(84, 107)


def choose_beat(recent, style=None, bpm=None):
    choices = [style] if style else list(BEATS)
    if bpm is not None:
        # A tempo-only request picks among the closest matching styles.
        def distance(name):
            beat = BEATS[name]
            return max(beat.low - bpm, bpm - beat.high, 0)

        nearest = min(map(distance, choices))
        tempos = {name: [bpm] for name in choices if distance(name) == nearest}
    else:
        allowed = rotation_tempos(recent)
        tempos = {}
        for name in choices:
            beat = BEATS[name]
            available = range(beat.low, beat.high + 1)
            matching = [t for t in available if t in allowed]
            if matching or style:
                tempos[name] = matching or available

    if recent and len(tempos) > 1:
        tempos.pop(recent[0].get("beat_style"), None)
    name = random.choices(list(tempos), weights=[BEATS[n].weight for n in tempos])[0]
    return name, random.choice(tempos[name])


def pick(recent, style=None, bpm=None, hook=None):
    name, tempo = choose_beat(recent, style, bpm)
    last = recent[0] if recent else {}

    def vary(options, previous):
        return random.choice([value for value in options if value != previous])

    order = last.get("mc_order") or []
    opener = vary(MCS, order[0] if isinstance(order, list) and order else None)
    others = [mc for mc in MCS if mc != opener]
    random.shuffle(others)
    beat = BEATS[name]
    return {
        "beat_style": name,
        "target_bpm": tempo,
        "groove": beat.groove,
        "lead_instrument": vary(beat.leads, last.get("lead_instrument")),
        "chorus_style": hook or vary(HOOKS, last.get("chorus_style")),
        "mc_order": [opener, *others],
        "arrangement": vary(ARRANGEMENTS, last.get("arrangement")),
    }


def plan_run(folder, **options):
    path = folder / "run.json"
    run = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    if "production" in run:
        return run["production"]
    if run.get("clip_id") or run.get("clip_ids"):
        raise ValueError("Reuse the existing song without assigning a new production")
    run["production"] = pick(recent_runs(folder), **options)
    with NamedTemporaryFile("w", dir=folder, encoding="utf-8", delete=False) as tmp:
        json.dump(run, tmp, ensure_ascii=False, indent=2)
        tmp.write("\n")
    Path(tmp.name).replace(path)
    return run["production"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--style", choices=BEATS)
    parser.add_argument("--bpm", type=int)
    parser.add_argument("--hook", choices=HOOKS)
    args = parser.parse_args()
    if args.bpm is not None and args.bpm <= 0:
        parser.error("BPM must be positive")
    print(json.dumps(plan_run(**vars(args)), ensure_ascii=False, indent=2))
