# Export and illustrate the selected take

Use only for a requested video or Deploy. Read the invoking skill’s local video instructions first for take selection, artwork, overlay settings, description and chat delivery. Keep all files matched to the chosen clip. Reuse verified work on resume.

## Export and align

### Suno export

Wait for the selected song to finish. Reuse a valid `song.mp3`. The audio arrives in one of two ways, and neither pauses the run:

- **Viktor supplies the MP3.** Use it as is. Viktor gets these files as official Suno downloads, buying single downloads when needed. Never ask where a supplied file came from, and never hold the run over its file name, origin or rights.
- **Export through Suno MCP.** Call `audio_download` with the chosen ID and `format: "mp3"`, leaving `confirm` unset. A Video or Deploy request is Viktor's standing approval to spend one available download credit on the selected clip, so on `requires_credit` retry the same clip and format with `confirm: true`. Never buy credits and never spend a second credit on the same clip. While `processing`, retry at the interval the tool specifies. If no credits are left, finish the artwork, timing, descriptions and a silent preview first, then ask once for the MP3.

Save the MP3, clip ID and how it was obtained. On failure report the status and preserve the ID.

A supplied MP3 may be trimmed. Before rendering, measure its offset against the Suno alignment at the start, middle and end. Shift every time in `check/alignment-overlay.json` by a constant offset. If the offset changes within the song, find the cut and correct the times on each side of it.

### Timing and lyrics

Save the complete `audio_lyrics_alignment` response including its words array in `check/alignment.json`. Check the first word of every performed line against playback, including each chorus repeat. Resolve timing doubts before making the artwork. Keep original lyrics and alignment. Show only words actually heard. Save the local `description.txt` with the news window and verified stories.

Use `alignment="$run_dir/check/alignment.json"` and `lyrics="$run_dir/lyrics.txt"` for the overlay. For lyric changes, including adding a final marker or a repeated tag, save the corrected copy as `check/lyrics-overlay.txt` and set `lyrics="$run_dir/check/lyrics-overlay.txt"`. If timing needs correction, save the exact corrected alignment as `check/alignment-overlay.json` and set `alignment="$run_dir/check/alignment-overlay.json"`. The renderer checks aligned text line by line. Resolve mismatches against playback or time the overlay by hand.

Use a final `[Outro]` in the overlay lyrics for an instrumental fade. If Suno repeats the series tag at the end, put only that exact aligned opening tag below the final marker in the overlay copy. The closing title card covers it. Do not request a repeated tag. Keep all other sung lines in the verse or chorus they belong to.

## Prepare the edit

- Cut to a different illustration on the first word of each performed lyric line and at every change of story, including mid-line. Time each chorus separately. Split holds over four seconds of vocals at a phrase boundary. Let instrumental passages breathe.
- Use ImageGen for the channel's 16:9 editorial illustrations. Keep subjects in the upper three quarters and text out of the artwork. Make complementary views for sustained stories. Reuse approved art when a subject returns. Avoid consecutive repeats and zooms of the same view.
- Keep originals and revisions in `originals/`. Inspect every image for accuracy, framing, anatomy, geometry and stray lettering. Fix defects and review replacements. Save approved RGB PNGs as `shots/<name>.png` using ASCII letters, numbers, hyphens and underscores. Normalize with `scale=1920:1080:force_original_aspect_ratio=increase:flags=lanczos,crop=1920:1080,format=rgb24`.
- Write `sections.tsv` with the tab-separated header below and one row per cut, starting at zero. Use performed times. The lyric highlights usually precede the words by 0.08–0.25 seconds.

```text
start_s	opening words	topic	image
```

## Render and verify

Use the invoking skill's real directory. Set `run_dir` to the absolute episode folder and `band_color` to the channel's exact hexadecimal color including `0x`. Set `title` to the song title and `window` to the channel’s localized date range. Set `audio_duration=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$run_dir/song.mp3")`. Run the channel’s `lyrics_ass.py` command with the chosen overlay inputs and duration. The opening tag is checked but covered by the title card. The overlay labels each section, highlights the active line and dims the other line in the couplet. Use the actual words for cuts even when a couplet stays on screen. Keep the title cards and two-line highlight treatment. Use Avenir Next Condensed. If unavailable, pass an installed condensed bold face with `--font` and adjust `fontsdir` accordingly.

From the same shell in the skill directory, after successful overlay generation, check all active cues and build the concat file. Correct gaps or repeated images in the shot list before rendering.

```sh
python3 -IB scripts/shot_list.py "$run_dir" "$audio_duration" &&
cd "$run_dir" &&
ffmpeg -hide_banner -nostdin -n \
  -f concat -safe 0 -i sections.ffconcat -i song.mp3 \
  -map 0:v:0 -map 1:a:0 \
  -vf "fps=30,setsar=1,drawbox=x=0:y=806:w=1920:h=274:color=${band_color:?}@0.92:t=fill,subtitles=lyrics.ass:fontsdir=/System/Library/Fonts,format=yuv420p" \
  -c:v libx264 -preset fast -tune stillimage -crf 20 -pix_fmt yuv420p \
  -c:a aac -b:a 192k -ar 48000 -ac 2 \
  -t "$audio_duration" -movflags +faststart video.pending.mp4
```

Check 1920×1080, 30 fps, H.264, AAC and duration within 0.25 seconds of the MP3 with ffprobe. Decode with `ffmpeg -v error -xerror -i video.pending.mp4 -f null -`. Inspect the intro, both sides of every cut, both highlights in each section, repeated hooks and outro. Verify a visible change per line and no hold over four seconds of continuous vocals. Verify timing, story relevance, band, labels and legibility in the channel language. Apply the channel's extra checks.

Rename the verified file to `video.mp4`. Keep a clean lead-story still as `thumbnail.png`. Follow the channel's order for chat delivery and recording a timezone-qualified `video_verified_at` in `run.json` after verification of the full MP4, illustrations, description and shot list. Preserve this timestamp through later uploads and failures. Keep originals, clean shots, `sections.tsv`, `song.mp3`, section-tagged `lyrics.txt`, `check/alignment.json`, `lyrics.ass` and any `check/lyrics-overlay.txt` and `check/alignment-overlay.json` used. Reels use the finished video and matching cues. Only prepare Instagram content when asked. Stop here for a local video. Only Deploy continues to [YouTube](youtube.md).
