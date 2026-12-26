"""Build the burned-in lyric overlay (lyrics.ass) from a Suno lyric alignment.

Shows the current couplet in the lower third of a 1920x1080 frame with the line
being rapped highlighted, a small section label, and a title card in the intro
and outro. Python 3, standard library only.

    python3 scripts/lyrics_ass.py ALIGNMENT.json LYRICS.txt OUT.ass \
        --title "Song title" --subtitle "Rapové Novinky  ·  14. – 20. december 2026" \
        --duration 189.32

ALIGNMENT.json is the saved answer of audio_lyrics_alignment for the selected
clip (an object with `words`). LYRICS.txt is the run's lyrics.txt; its section
markers give the structure. An `[Intro...]` section holds the spoken series
tag: its text is checked like every other line, and the title card stays up
over it until the first verse. A final [Outro] can be instrumental or repeat
the spoken tag under the closing title card. The script stops if the aligned text is not the
written lyrics, line for line. It prints the vocal entry of each verse and
chorus, which is also what sections.tsv needs.
"""
import argparse
import json
import re
import statistics
import sys

LEAD = 0.25      # a couplet appears this long before its first word
SWITCH = 0.08    # the highlight moves this long before the second line starts
TAIL = 0.60      # the last couplet of a section stays this long after its last word
GAP = 2.5        # a pause this long after a line's first fragments means they were misplaced
Y_LABEL, Y_ROW1, Y_ROW2 = 850, 915, 993
LABELS = {
    "sk": {"verse": "{n}. SLOHA", "chorus": "REFRÉN"},
    "en": {"verse": "VERSE {n}", "chorus": "CHORUS"},
}

HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Active,{font},60,&H00DDEEF5,&H00DDEEF5,&H00281408,&H00000000,-1,0,0,0,100,100,0,0,1,2,0,5,40,40,0,1
Style: Dim,{font},60,&H9CDDEEF5,&H9CDDEEF5,&HC0281408,&H00000000,-1,0,0,0,100,100,0,0,1,2,0,5,40,40,0,1
Style: Label,{font},30,&H004A5AE0,&H004A5AE0,&H00281408,&H00000000,-1,0,0,0,100,100,6,0,1,0,0,5,40,40,0,1
Style: Title,{font},92,&H00DDEEF5,&H00DDEEF5,&H00281408,&H00000000,-1,0,0,0,100,100,1,0,1,2,0,5,40,40,0,1
Style: Sub,{font},42,&H40DDEEF5,&H40DDEEF5,&H00281408,&H00000000,0,0,0,0,100,100,2,0,1,0,0,5,40,40,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def norm(text):
    return re.sub(r"\s+", " ", text).strip()


def written_sections(path, language="sk"):
    """Sections of lyrics.txt as [{'kind', 'label', 'lines'}], title line skipped."""
    sections, verses = [], 0
    for raw in open(path, encoding="utf-8"):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("["):
            marker = line.lower()
            kind = "verse"
            for name in ("intro", "chorus", "outro"):
                if marker.startswith("[" + name):
                    kind = name
                    break
            verses += kind == "verse"
            label = LABELS[language].get(kind, "").format(n=verses)
            sections.append({"kind": kind, "label": label, "lines": []})
        elif not sections:
            raise SystemExit("lyrics.txt has a lyric line before the first section marker")
        else:
            sections[-1]["lines"].append(line)
    return sections


def aligned_lines(path):
    """Sung lines as [{'text', 'start', 'end'}] in the order they were aligned."""
    words = json.load(open(path, encoding="utf-8"))["words"]
    lines, cur = [], {"text": "", "spans": []}
    for word in words:
        for ch in word["word"]:
            if ch == "\n":
                lines.append(cur)
                cur = {"text": "", "spans": []}
                continue
            cur["text"] += ch
            if ch.strip() and (not cur["spans"] or cur["spans"][-1] is not word):
                cur["spans"].append(word)
    lines.append(cur)
    out = []
    for line in lines:
        text = line["text"].strip()
        if not text or text.startswith("["):
            continue
        spans = line["spans"]
        first = 0
        for k in range(min(4, len(spans) - 1)):      # fragments stranded before a long pause
            if spans[k + 1]["start_s"] - spans[k]["end_s"] > GAP:
                first = k + 1
        out.append({"text": text, "start": spans[first]["start_s"], "end": spans[-1]["end_s"]})
    return out


def stamp(seconds):
    seconds = max(seconds, 0)
    return f"{int(seconds // 3600)}:{int(seconds % 3600 // 60):02d}:{seconds % 60:05.2f}"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("alignment")
    parser.add_argument("lyrics")
    parser.add_argument("out")
    parser.add_argument("--title", required=True)
    parser.add_argument("--subtitle", required=True)
    parser.add_argument("--duration", type=float, required=True, help="length of the exported audio in seconds")
    parser.add_argument("--font", default="Avenir Next Condensed")
    parser.add_argument("--language", choices=LABELS, default="sk", help="section label language")
    args = parser.parse_args()

    sections = written_sections(args.lyrics, args.language)
    sung = aligned_lines(args.alignment)
    written = [line for section in sections for line in section["lines"]]
    if [norm(l["text"]) for l in sung] != [norm(l) for l in written]:
        raise SystemExit(f"Aligned text differs from lyrics.txt ({len(sung)} sung lines, {len(written)} written); "
                         "time the overlay by hand or fix the lyrics file")
    if any(section["kind"] == "intro" for section in sections[1:]):
        raise SystemExit("An intro section must come first")
    if any(section["kind"] == "outro" for section in sections[:-1]):
        raise SystemExit("An outro section must come last")
    if sections and sections[-1]["kind"] == "outro":
        # The closing title starts after the last sung couplet, even if the tag returns.
        tag = sections.pop()["lines"]
        if tag:
            if not sections or sections[0]["kind"] != "intro" or tag != sections[0]["lines"]:
                raise SystemExit("Only the opening series tag can be repeated under the closing title")
            sung = sung[:-len(tag)]
    intro_lines = len(sections[0]["lines"]) if sections and sections[0]["kind"] == "intro" else 0
    if any(not section["lines"] or len(section["lines"]) % 2 for section in sections if section["kind"] != "intro"):
        raise SystemExit("Every verse and chorus needs an even number of lines (couplets)")
    if len(sung) <= intro_lines:
        raise SystemExit("No verse or chorus lines to show")
    typical = statistics.median(l["end"] - l["start"] for l in sung[intro_lines:])

    events = []

    def add(start, end, style, y, text, fade=False):
        if end - start < 0.05:
            return
        fx = "\\fad(150,0)" if fade else ""
        text = text.replace("{", "(").replace("}", ")")
        events.append(f"Dialogue: 0,{stamp(start)},{stamp(end)},{style},,0,0,0,,{{\\pos(960,{y}){fx}}}{text}")

    first_word = sung[intro_lines]["start"]      # the title card covers the spoken tag as well
    add(0.6, first_word - 0.7, "Title", 912, args.title, True)
    add(0.6, first_word - 0.7, "Sub", Y_ROW2, args.subtitle, True)

    i = 0
    for n, section in enumerate(sections):
        lines = sung[i:i + len(section["lines"])]
        i += len(lines)
        if section["kind"] == "intro":
            continue
        following = sung[i]["start"] if i < len(sung) else None
        last = lines[-1]
        last_end = min(last["end"], last["start"] + 1.2 * typical)   # the aligner stretches a section's last word
        section_end = last_end + TAIL
        if following is not None:
            section_end = min(section_end, following - LEAD)
        section["start"] = lines[0]["start"]
        add(lines[0]["start"] - LEAD, section_end, "Label", Y_LABEL, section["label"], True)
        for c in range(0, len(lines), 2):
            a, b = lines[c], lines[c + 1]
            shown = a["start"] - LEAD
            hidden = lines[c + 2]["start"] - LEAD if c + 2 < len(lines) else section_end
            switch = b["start"] - SWITCH
            add(shown, switch, "Active", Y_ROW1, a["text"], True)
            add(switch, hidden, "Dim", Y_ROW1, a["text"])
            add(shown, switch, "Dim", Y_ROW2, b["text"], True)
            add(switch, hidden, "Active", Y_ROW2, b["text"])

    outro = min(sung[-1]["end"], sung[-1]["start"] + 1.2 * typical) + 1.6
    add(outro, args.duration - 0.5, "Title", 912, args.title, True)
    add(outro, args.duration - 0.5, "Sub", Y_ROW2, args.subtitle, True)

    with open(args.out, "w", encoding="utf-8") as handle:
        handle.write(HEADER.format(font=args.font) + "\n".join(events) + "\n")
    print(f"{len(events)} events, {len(sung)} lines", file=sys.stderr)
    for section in sections:
        if section["kind"] != "intro":
            print(f'{section["start"]:.3f}\t{section["label"]}')


if __name__ == "__main__":
    main()
