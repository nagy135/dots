"""Plan cuts from the performed lines and render only the requested section."""
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "rapove-novinky-generate/scripts"))
from lyrics_ass import aligned_lines, norm, written_sections

PARTS = ("verse-1", "chorus", "verse-2")


def plan(src, part):
    groups = written_sections(src / "lyrics.txt")
    expected = [norm(line) for g in groups for line in g["lines"]]
    timing = src / "check/alignment-overlay.json"
    if not timing.exists():
        timing = src / "check/alignment.json"
    sung = aligned_lines(timing)
    if not (src / "song.mp3").is_file():
        raise ValueError("Missing archived song.mp3")
    offset = 0
    if groups and groups[0]["kind"] == "intro":
        offset = len(groups.pop(0)["lines"])
    if [g["kind"] for g in groups[:4]] != ["verse", "chorus", "verse", "chorus"]:
        raise ValueError("Check section markers in lyrics.txt")
    index = PARTS.index(part)
    offset += sum(len(g["lines"]) for g in groups[:index])
    group = groups[index]
    stop = offset + len(group["lines"])
    # Only require agreement through the next entry. A trailing spoken tag is common.
    if stop >= len(sung) or [norm(x["text"]) for x in sung[:stop+1]] != expected[:stop+1]:
        raise ValueError("Check lyric alignment before cutting this section")
    lines = sung[offset:stop]
    times = [x["start"] for x in sung[offset:stop+1]]
    if not lines or any(a >= b for a, b in zip(times, times[1:])) or times[0] < 0:
        raise ValueError("Invalid line timing")
    start, end = times[0], times[-1]
    if not 3 <= end - start <= 900:
        raise ValueError("Invalid Reel duration")
    cuts = {}
    previous = -1
    for row in (src / "sections.tsv").read_text().splitlines():
        if not row.strip() or row.startswith("start_s\t"):
            continue
        seconds, _, topic, image = row.split("\t")
        t = float(seconds)
        if t < 0 or t <= previous or not re.fullmatch(r"shots/[A-Za-z0-9_-]+\.png", image):
            raise ValueError("Invalid shot list")
        previous = t
        if t >= end:
            break
        # The shot already visible when the verse starts carries over to frame zero.
        cuts[max(t, start)] = dict(at=max(t, start), image=image, topic=topic)
    if start not in cuts:
        raise ValueError("No shot at the start of this section")
    return dict(part=part, label=group["label"], start=start, end=end,
                lines=lines, cuts=list(cuts.values()))


HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0
ScaledBorderAndShadow: yes
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Line,Avenir Next Condensed,76,&H00FFFFFF,&H00FFFFFF,&H00261910,&H00000000,-1,0,0,0,100,100,0,0,1,2,0,5,72,148,0,1
Style: Label,Avenir Next Condensed,43,&H0046CBFF,&H0046CBFF,&H00261910,&H00000000,-1,0,0,0,100,100,4,0,1,1,0,5,72,148,0,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def stamp(seconds):
    cs = round(seconds * 100)
    return f"0:{cs//6000:02}:{cs//100%60:02}.{cs%100:02}"


def overlay(section):
    duration = section["end"] - section["start"]
    events = [HEADER, f'Dialogue: 0,0:00:00.00,{stamp(duration)},Label,,0,0,0,,'
              r'{\pos(500,315)}RAPOVÉ NOVINKY   /   ' + section["label"]]
    for i, line in enumerate(section["lines"]):
        start = line["start"] - section["start"]
        end = (section["lines"][i+1]["start"] - section["start"]
               if i+1 < len(section["lines"]) else duration)
        text = re.sub(r"[{}\\]", "", line["text"])
        size = min(78, round(78 * (54 / max(54, len(text))) ** 0.5))
        events.append(f'Dialogue: 0,{stamp(start)},{stamp(end)},Line,,0,0,0,,'
                      rf'{{\pos(500,1235)\fs{size}\fad(45,0)}}' + text)
    return "\n".join(events) + "\n"


def render(src, section):
    start, end = section["start"], section["end"]
    duration = end - start
    Path("lyrics.ass").write_text(overlay(section))
    commands = ["ffconcat version 1.0"]
    cuts = section["cuts"]
    for i, cut in enumerate(cuts):
        until = cuts[i+1]["at"] if i+1 < len(cuts) else end
        image = str(src / cut["image"]).replace("'", "'\\''")
        commands += [f"file '{image}'", f'duration {until - cut["at"]:.6f}']
    commands.append(commands[-2])
    Path("shots.ffconcat").write_text("\n".join(commands) + "\n")
    # Keep the whole illustration. Blur only the extension behind the title and lyrics.
    filters = (
        "[0:v]scale=1080:608,setsar=1,split[art][base];"
        "[base]scale=270:480:force_original_aspect_ratio=increase,crop=270:480,"
        "gblur=sigma=22,scale=1080:1920,drawbox=c=0x081323@0.76:t=fill[bg];"
        "[bg][art]overlay=0:392,fps=30,subtitles=lyrics.ass:fontsdir=/System/Library/Fonts,"
        "format=yuv420p[v]"
    )
    subprocess.run([
        "ffmpeg", "-v", "error", "-nostdin", "-n", "-f", "concat", "-safe", "0",
        "-i", "shots.ffconcat", "-ss", str(start), "-i", src / "song.mp3",
        "-filter_complex", filters, "-map", "[v]", "-map", "1:a:0",
        "-af", f"afade=t=in:d=0.008,afade=t=out:st={duration-0.045}:d=0.045",
        "-t", str(duration), "-c:v", "libx264", "-preset", "fast", "-crf", "19",
        "-maxrate", "12M", "-bufsize", "20M", "-c:a", "aac", "-b:a", "128k",
        "-ar", "48000", "-ac", "2", "-movflags", "+faststart", "reel.mp4"
    ], check=True)
    streams = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_streams", "-of", "json", "reel.mp4"
    ]))["streams"]
    video, audio = streams
    if ((video["width"], video["height"], video["codec_name"]) != (1080, 1920, "h264")
            or audio["codec_name"] != "aac"
            or any(abs(float(track["duration"]) - duration) > 0.15 for track in streams)):
        raise ValueError("Check Reel streams and timing")


if __name__ == "__main__":
    action, folder, part = sys.argv[1:]
    src = Path(folder).resolve()
    section = plan(src, part)
    if action == "render":
        render(src, section)
    elif action != "plan":
        raise SystemExit("Expected plan or render")
    print(json.dumps(section, ensure_ascii=False))
