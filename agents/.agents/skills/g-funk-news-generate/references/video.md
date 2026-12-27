# Illustrated lyric video

Work in the episode folder for the selected clip. Check its ID against the export and alignment before reuse. If switching takes, keep separate media and timing files. Before finishing, move the chosen take's files to the top of the episode folder and rename the older lyrics. The YouTube, post and Reel tools only look there. Set `clip_id` and `song_url` in run.json to that take. Set `run_dir` to the absolute folder containing that take's files, `title` to the song title and `window` to the English date range. Resolve the real skill directory before running its shared scripts.

## Export and timing

Wait for the selected clip to complete. Reuse its valid `song.mp3`. Otherwise use Suno MCP `audio_download` with the ID and MP3 format, leaving confirm unset. If a credit is required, obtain the tool's required approval before confirming the same export. Follow its processing interval. Limit the export to one credit for this take. Save the file, clip ID and export status. Stop on failure with the status and ID.

Save the complete `audio_lyrics_alignment` object with its words array as `check/alignment.json`. Check the first word of each performed line, including each hook repeat, against playback. Keep the original text and alignment. If the performance differs, make corrected overlay copies and use their paths below. Only show words actually heard. Save an English `description.txt` covering the dates and verified stories.

Use a final `[Outro]` for an instrumental fade. If Suno repeats the series tag at the end, put the aligned tag below that marker in the overlay copy. The closing title card covers it. Keep sung lines in the verse or chorus they belong to.

From the skill folder, generate the lower band with the current couplet and active line highlighted. On systems without Avenir Next Condensed, pass an installed condensed typeface with `--font`.

```sh
audio_duration=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$run_dir/song.mp3")
python3 -I scripts/lyrics_ass.py "$run_dir/check/alignment.json" "$run_dir/lyrics.txt" "$run_dir/lyrics.ass" \
  --language en --title "$title" --subtitle "G-Funk News  ·  $window" --duration "$audio_duration"
```

## Artwork and edit

Plan a new illustration at the first word of each line and wherever the story changes. Split vocal holds longer than four seconds at phrase boundaries. Time each chorus separately. Let instrumental passages breathe.

Use ImageGen for original 16:9 editorial illustrations. Give the series a late-night West Coast print look with ink shadows, amber streetlights, teal reflections and restrained halftone texture. Keep places and objects true to each story. Use the studio or cruising motif for the intro and transitions. Keep subjects in the upper three quarters and leave text out of the art. Make several complementary views per sustained story, such as a location, action and detail. Reuse approved shots when a subject returns. Avoid consecutive repeats and zooms of the same view.

Keep every revision in `originals/`. Inspect each image for misleading details, anatomy, text and framing. Fix defects before saving approved RGB PNGs under `shots/` with short ASCII names. Normalize to 1920×1080 with FFmpeg's `scale=1920:1080:force_original_aspect_ratio=increase:flags=lanczos,crop=1920:1080,format=rgb24`. Copy the best clean lead-story still to `thumbnail.png`.

Write `sections.tsv` with this tab-separated header and one row per cut. Replace the sample cues with performed times. Active lyric cues lead the words by 0.08–0.25 seconds.

```text
start_s	opening words	topic	image
0.000	G-Funk News	Intro	shots/studio.png
5.220	The night train	Rail	shots/platform.png
7.830	Across the bay	Rail	shots/bridge.png
```

## Render and verify

From the skill folder, check every lyric entry and build the shot sequence. Fix reported gaps or repeated images before rendering. Adjust the font directory for other systems.

```sh
python3 -IB scripts/shot_list.py "$run_dir" "$audio_duration" &&
cd "$run_dir" &&
ffmpeg -hide_banner -nostdin -n \
  -f concat -safe 0 -i sections.ffconcat -i song.mp3 -map 0:v:0 -map 1:a:0 \
  -vf "fps=30,setsar=1,drawbox=x=0:y=806:w=1920:h=274:color=0x081C24@0.92:t=fill,subtitles=lyrics.ass:fontsdir=/System/Library/Fonts,format=yuv420p" \
  -c:v libx264 -preset fast -tune stillimage -crf 20 -pix_fmt yuv420p \
  -c:a aac -b:a 192k -ar 48000 -ac 2 -t "$audio_duration" -movflags +faststart video.pending.mp4
```

Confirm 1920×1080 H.264 video, AAC audio and duration within 0.25 seconds of the MP3 with ffprobe. Decode with `ffmpeg -v error -xerror -i video.pending.mp4 -f null -`. Inspect the intro, both sides of cuts, both highlights in each section, repeated hooks and outro. Verify English labels, readable lines, image relevance and sync. Rename the verified file to `video.mp4`, record `video_verified_at` with timezone in run.json and deliver the local video and thumbnail in chat. Stop there unless the mode is Deploy.
