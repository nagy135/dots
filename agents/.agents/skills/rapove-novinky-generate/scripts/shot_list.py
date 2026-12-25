"""Check the edit against the finished lyric cues before building sections.ffconcat."""
import re
import sys
from pathlib import Path


def build(folder, duration):
    shots = []
    for row in (folder / "sections.tsv").read_text().splitlines():
        if not row.strip() or row.startswith("start_s\t"):
            continue
        seconds, _, _, image = row.split("\t")
        at = float(seconds)
        if not re.fullmatch(r"shots/[A-Za-z0-9_-]+\.png", image) or not (folder / image).is_file():
            raise ValueError(f"Invalid shot at {at}s: {image}")
        if not 0 <= at < duration or (shots and at <= shots[-1][0]):
            raise ValueError(f"Invalid cut time: {at}s")
        if shots and image == shots[-1][1]:
            raise ValueError(f"Choose a different image at {at}s: {image}")
        shots.append((at, image))
    if not shots or shots[0][0] != 0:
        raise ValueError("Start the shot list at zero")

    # Active cues lead the sung words slightly. Include the first line after the intro.
    entries = []
    for row in (folder / "lyrics.ass").read_text().splitlines():
        if row.startswith("Dialogue:"):
            _, start, _, style, _ = row.split(",", 4)
            if style == "Active":
                h, m, s = start.split(":")
                entries.append(int(h) * 3600 + int(m) * 60 + float(s))
    if not entries:
        raise ValueError("Missing active lyric cues")
    missing = [f"{t:.2f}" for t in entries if not any(t - 0.1 <= at <= t + 0.45 for at, _ in shots)]
    if missing:
        raise ValueError("Missing image changes near lyric entries (s): " + ", ".join(missing))

    commands = ["ffconcat version 1.0"]
    for i, (start, name) in enumerate(shots):
        end = shots[i+1][0] if i+1 < len(shots) else duration
        commands.extend([f"file '{name}'", "option framerate 30", f"duration {end-start:.6f}"])
    commands.extend([f"file '{shots[-1][1]}'", "option framerate 30"])
    return "\n".join(commands) + "\n"


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    output = build(folder, float(sys.argv[2]))
    (folder / "sections.ffconcat").write_text(output)
