# G-Funk News video

Work in the episode folder for the selected clip. Check its ID against the export and alignment before reuse. If switching takes, keep separate media and timing files. Before finishing, move the chosen take's files to the top of the episode folder and rename the older lyrics. The YouTube, post and Reel tools only look there. Set `clip_id` and `song_url` in run.json to that take. Set `run_dir` to the absolute folder containing that take's files, `title` to the song title and `window` to the English date range. Resolve the real skill directory before running its shared scripts.

Follow [the shared video workflow](../../news-workflows/video.md). Save an English `description.txt` covering the dates and verified stories. Use the lead-story still without text for `thumbnail.png`.

Give the series a late-night West Coast print look with ink shadows, amber streetlights, teal reflections and restrained halftone texture. Keep places and objects true to each story. Use the studio or cruising motif for the intro and transitions. Make several complementary views per sustained story, such as a location, action and detail.

Example `sections.tsv` with sample cues to replace with performed times

```text
start_s	opening words	topic	image
0.000	G-Funk News	Intro	shots/studio.png
5.220	The night train	Rail	shots/platform.png
7.830	Across the bay	Rail	shots/bridge.png
```

From the skill folder, use the inputs and duration defined in the shared guide.

```sh
band_color=0x081C24
python3 -I scripts/lyrics_ass.py "$alignment" "$lyrics" "$run_dir/lyrics.ass" \
  --language en --title "$title" --subtitle "G-Funk News  ·  $window" --duration "$audio_duration"
```

Check the English labels. After verification record `video_verified_at` with timezone in `run.json` and deliver the local video and thumbnail in chat. Stop there unless the mode is Deploy.
