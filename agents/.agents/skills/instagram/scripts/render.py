"""Plan cuts from the performed lines and render only the requested section."""
import json
import re
import subprocess
import sys
from pathlib import Path

VERSE = {"sk": r"([1-9][0-9]*)\. SLOHA", "en": r"VERSE ([1-9][0-9]*)"}
CHORUS = {"sk": "REFRÉN", "en": "CHORUS"}
BRANDS = {"sk": "RAPOVÉ NOVINKY", "en": "G-FUNK NEWS"}
FPS = 30


def frame(timecode):
    # ASS timestamps are centiseconds. Select the first visible frame at or after the cue.
    h, m, s = timecode.split(":")
    cs = (int(h) * 3600 + int(m) * 60) * 100 + int(s.replace(".", ""))
    return (cs * FPS + 99) // 100


def sections(src, language):
    verses = {}
    chorus = None
    lines = []
    for row in (src / "lyrics.ass").read_text().splitlines():
        if not row.startswith("Dialogue:"):
            continue
        _, start, end, style, _, _, _, _, _, text = row.split(",", 9)
        if style not in ("Label", "Active"):
            continue
        text = re.sub(r"\{[^}]*\}", "", text)
        cue = frame(start), frame(end), text
        if style == "Active":
            lines.append(cue)
        elif text == CHORUS[language] and chorus is None:
            chorus = cue
        elif match := re.fullmatch(VERSE[language], text):
            verses.setdefault(int(match[1]), cue)

    if verses and max(verses) != len(verses):
        raise ValueError("Check verse numbering in the verified video subtitles")
    # Keep the existing draft order even for songs that open with the chorus.
    parts = {}
    if verses:
        parts["verse-1"] = verses.pop(1)
    if chorus:
        parts["chorus"] = chorus
    for n in sorted(verses):
        parts[f"verse-{n}"] = verses[n]
    if not parts:
        raise ValueError("No verse or chorus labels in the verified video subtitles")
    return parts, lines


def plan(src, part, parts, cues):
    spans = [parts[name] for name in part.split("+")]
    if any(not 0 <= right[0] - left[1] <= 2 * FPS for left, right in zip(spans, spans[1:])):
        raise ValueError("Join only sections that follow each other in the song")
    lines = []
    for first, stop, _ in spans:
        active = sorted(cue for cue in cues if first <= cue[0] < stop)
        if (not active or len(active) % 2 or active[0][0] != first or active[-1][1] != stop
                or any(a >= b for a, b, _ in active)
                or any(left[1] != right[0] for left, right in zip(active, active[1:]))
                or not 3 * FPS <= stop - first <= 900 * FPS):
            raise ValueError("Check the finished video's lyric timing and couplets")
        lines += [dict(start=a / FPS, end=b / FPS, text=text) for a, b, text in active]
    first, stop = spans[0][0], spans[-1][1]
    label = " + ".join(span[2] for span in spans)
    start, end = first / FPS, stop / FPS
    # Each label stays up through any gap until the next section starts.
    ends = [span[0] for span in spans[1:]] + [stop]
    labels = [dict(start=a / FPS, end=b / FPS, text=text) for (a, _, text), b in zip(spans, ends)]
    # Retain the original shot list for caption context only.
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
    return dict(part=part, label=label, start=start, end=end,
                source=dict(source=str(src / "video.mp4"), fps=FPS, first_frame=first, stop_frame=stop),
                lines=lines, cuts=list(cuts.values()), **(dict(labels=labels) if len(labels) > 1 else {}))


HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0
ScaledBorderAndShadow: yes
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Active,Avenir Next Condensed,70,&H00FFFFFF,&H00FFFFFF,&H00261910,&H00000000,-1,0,0,0,100,100,0,0,1,2,0,5,72,148,0,1
Style: Dim,Avenir Next Condensed,70,&H85FFFFFF,&H85FFFFFF,&H85261910,&H00000000,-1,0,0,0,100,100,0,0,1,2,0,5,72,148,0,1
Style: Label,Avenir Next Condensed,43,&H0046CBFF,&H0046CBFF,&H00261910,&H00000000,-1,0,0,0,100,100,4,0,1,1,0,5,72,148,0,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def stamp(seconds):
    cs = round(seconds * FPS) * 100 // FPS
    return f"0:{cs//6000:02}:{cs//100%60:02}.{cs%100:02}"


def overlay(section, language):
    offset = section["start"]
    events = [HEADER.rstrip()]
    for i, label in enumerate(section.get("labels", [dict(section, text=section["label"])])):
        fade = "" if i else r"\fad(150,0)"
        events.append(f'Dialogue: 0,{stamp(label["start"] - offset)},{stamp(label["end"] - offset)},Label,,0,0,0,,'
                      rf'{{\pos(500,340){fade}}}' + BRANDS[language] + '   /   ' + label["text"])
    lines = section["lines"]
    # Fade in both rows once per couplet. Only the highlight changes on line two.
    for i in range(0, len(lines), 2):
        pair = lines[i:i+2]
        for row, y in enumerate((1045, 1240)):
            text = re.sub(r"[{}\\]", "", pair[row]["text"])
            size = rf"\fs{round(70 * (56 / len(text)) ** 0.5)}" if len(text) > 56 else ""
            for active, cue in enumerate(pair):
                start = cue["start"] - section["start"]
                end = cue["end"] - section["start"]
                style = "Active" if row == active else "Dim"
                fade = r"\fad(150,0)" if active == 0 else ""
                events.append(f'Dialogue: 0,{stamp(start)},{stamp(end)},{style},,0,0,0,,'
                              rf'{{\pos(500,{y}){size}{fade}}}' + text)
    return "\n".join(events) + "\n"


def render(src, section, language):
    start, end = section["start"], section["end"]
    duration = end - start
    Path("lyrics.ass").write_text(overlay(section, language))
    # Keep every original picture cut and audio sample in the selected interval.
    # Remove the landscape lyric band and reflow its cues for the vertical canvas.
    filters = (
        "[0:v]crop=iw:trunc(ih*806/1080/2)*2:0:0,scale=1080:454,setsar=1,split[art][base];"
        "[base]scale=270:480:force_original_aspect_ratio=increase,crop=270:480,"
        "gblur=sigma=22,scale=1080:1920,drawbox=c=0x081323@0.76:t=fill[bg];"
        "[bg][art]overlay=0:414,subtitles=lyrics.ass:fontsdir=/System/Library/Fonts,"
        "format=yuv420p[v]"
    )
    subprocess.run([
        "ffmpeg", "-v", "error", "-nostdin", "-n", "-ss", str(start), "-i", src / "video.mp4",
        "-filter_complex", filters, "-map", "[v]", "-map", "0:a:0",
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
    action, folder, *args, language = sys.argv[1:]
    src = Path(folder).resolve()
    parts, cues = sections(src, language)
    if action == "parts":
        print(json.dumps(list(parts)))
    elif action in ("plan", "render"):
        part, = args
        section = plan(src, part, parts, cues)
        if action == "render":
            render(src, section, language)
        print(json.dumps(section, ensure_ascii=False))
    else:
        raise SystemExit("Expected parts, plan or render")
