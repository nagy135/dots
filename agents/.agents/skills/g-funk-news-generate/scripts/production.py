"""Pick and persist the sound for one G-Funk News episode."""
import argparse
import json
import random
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import NamedTuple


class Style(NamedTuple):
    low: int
    high: int
    groove: str
    bass: str
    leads: tuple
    avoid: str


STYLES = {
    "classic_cruise": Style(
        90, 93, "crisp snaps and claps, smooth late-night cruising pulse",
        "deep rolling Moog bassline",
        ("high whiny portamento synth", "talk-box synth", "funky clav"),
        "plucked bass, live rock drums"),
    "live_pocket": Style(
        94, 97, "lightly swung live drums, dry punchy kick, rimshot snare, loose hi-hats",
        "elastic Moog bass with short syncopated notes and little octave jumps",
        ("muted electric funk guitar", "wah guitar", "funky clav"),
        "talk-box, constant high synth lead, disco"),
    "plucked_bounce": Style(
        95, 99, "bouncy swung kick, dry snare, light shakers",
        "plucked fingered electric bass carrying the main riff, short bouncy notes with gaps between phrases",
        ("warm Rhodes chord stabs", "muted electric funk guitar", "short brass stabs"),
        "rolling bassline, sustained gliding synth bass, talk-box, constant high synth lead"),
    "midnight": Style(
        84, 88, "sparse half-empty drums, soft rimshots, wide open space",
        "round low sub bass, few notes, long rests",
        ("spacious Rhodes chords", "soft vibraphone", "distant gliding synth"),
        "busy bassline, talk-box, bright brass, claps on every beat"),
    "soul_band": Style(
        88, 92, "warm live soul drums, tambourine, relaxed backbeat",
        "melodic fingered electric bass walking between the chords",
        ("Hammond organ", "wah guitar", "smooth string section"),
        "synth bass, talk-box, high whiny synth, drum machine"),
}
HOOKS = ("held_notes", "rhythmic", "call_and_response", "low_harmonies")
ARRANGEMENTS = (
    "Verse one on bass and drums alone, the lead enters with the first chorus.",
    "Full groove from verse one, drums drop out for the first line of every chorus.",
    "Lead riff from the first bar, verse two stripped to bass and light percussion.",
    "Sparse first verse, fuller second, verse three opens with two bars of bare drums.",
)
# Every episode made before the rotation used this sound.
ORIGINAL = {"style": "classic_cruise", "lead_instrument": "high whiny portamento synth",
            "hook": "held_notes"}


def recent_plans(folder):
    """Plans of the last two finished songs, newest first."""
    recent = []
    for path in sorted(folder.parent.glob("*/run.json"), reverse=True):
        if path.parent.name >= folder.name:
            continue
        try:
            run = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(run, dict) and run.get("preferred"):
            recent.append(run.get("production") or ORIGINAL)
        if len(recent) == 2:
            break
    return recent


def choose_style(recent, style=None, bpm=None):
    if style:
        return style
    names = list(STYLES)
    if bpm is not None:
        def distance(name):
            return max(STYLES[name].low - bpm, bpm - STYLES[name].high, 0)

        nearest = min(map(distance, names))
        names = [name for name in names if distance(name) == nearest]
    used = {plan.get("style") for plan in recent}
    return random.choice([name for name in names if name not in used] or names)


def pick(recent, style=None, bpm=None, hook=None):
    name = choose_style(recent, style, bpm)
    chosen = STYLES[name]
    last = recent[0] if recent else {}

    def vary(options, key):
        return random.choice([value for value in options if value != last.get(key)])

    return {
        "style": name,
        "target_bpm": bpm or random.randint(chosen.low, chosen.high),
        "groove": chosen.groove,
        "bass": chosen.bass,
        "lead_instrument": vary(chosen.leads, "lead_instrument"),
        "hook": hook or vary(HOOKS, "hook"),
        "arrangement": vary(ARRANGEMENTS, "arrangement"),
        "avoid": chosen.avoid,
    }


def plan_run(folder, **options):
    folder = folder.resolve()
    path = folder / "run.json"
    run = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    if "production" in run:
        return run["production"]
    if run.get("preferred") or run.get("generation"):
        raise ValueError("Reuse the existing song without assigning a new production")
    run["production"] = pick(recent_plans(folder), **options)
    with NamedTemporaryFile("w", dir=folder, encoding="utf-8", delete=False) as tmp:
        json.dump(run, tmp, ensure_ascii=False, indent=2)
        tmp.write("\n")
    Path(tmp.name).replace(path)
    return run["production"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--style", choices=STYLES)
    parser.add_argument("--bpm", type=int)
    parser.add_argument("--hook", choices=HOOKS)
    args = parser.parse_args()
    if args.bpm is not None and args.bpm <= 0:
        parser.error("BPM must be positive")
    print(json.dumps(plan_run(**vars(args)), ensure_ascii=False, indent=2))
