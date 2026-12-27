# Production and upload

## Suno generation

Use the authenticated [official Suno MCP](https://suno.com/mcp) exclusively for generation, playback or alignment, and export. If MCP access is unavailable, preserve the lyrics and any clip ID and report the blocker.

Before generating, check `account_usage.allowed_models`. Choose the highest-quality general-purpose song model available for faithful delivery of the supplied lyrics. Prefer the full model over lightweight or experimental variants. Pass its ID as `model` to `audio_create` unless Suno already defaults to that model. Record the model reported in the first clip's metadata.

Send `lyrics`, `style`, and `title` to `audio_create` with a run-specific idempotency key. Reuse the same creation key after a timeout so the retry gets the original batch. Save all IDs in `clip_ids` in response order. Pass all returned IDs to `audio_wait` in `ids`. Wait for playback in Create mode or completion for export. If still pending, repeat `audio_wait`. Compare playable clips using the selection rules in SKILL.md. Save the winner in `clip_id`, using the first playable clip on a tie. If none are playable, report their statuses and keep their IDs with the run.

Save the selected clip's `song_url`. If missing, check `audio_retrieve` for that ID. In Create mode return the song result and stop before export.

## Suno export

Only Download and Deploy may use a download credit. Limit the run to one credit for the selected song. Reuse a valid local export of that clip on resume.

For a new export, call `audio_download` with the selected ID and `format: "mp3"`, leaving `confirm` unset. If Suno answers `requires_credit`, obtain the approval required by the tool before retrying the same clip and format with `confirm: true`. While it answers `processing`, retry the same request at the cadence specified by the tool. Save the returned file as `song.mp3` before rendering. If export fails, report the exact status and keep the clip ID for resuming.

Check that the track's export rights cover its intended use. A Suno trial download is limited to personal, non-commercial use. Use a qualifying paid export or other documented permission for commercial use. Keep the Suno track ID and export status with the run. [Suno's current download and rights FAQ](https://help.suno.com/en/articles/13614785)

## Render the MP4

Reuse reviewed images, timing notes and any verified video in the song’s run folder.

1. Save the full `audio_lyrics_alignment` response for the selected Suno clip as `check/alignment.json`. Mark the first word of every performed line, including each chorus repeat. Aim for 2–3 seconds per image. Keep the shot changes independent of the two-line lyric display. Cut again at a phrase boundary for longer lines and at any mid-line change of story. Resolve uncertain timestamps with Suno MCP playback or `audio_listen`.
2. Build `sections.tsv` with the header and four tab-separated columns below. Start at zero and cut from the intro to the first sung line. For each new line, choose a genuinely different illustration tied to the words. For example, a single vote story might go from the chamber to a voting panel to the people affected. Reuse that set on later mentions. Never change news subjects just to vary the image. Hold during instrumental breaks and the outro.

```text
start_s	opening words	topic	image
0.000	Rapové novinky	Úvod	shots/studio.png
5.100	V parlamente	Hlasovanie	shots/chamber.png
7.740	Za návrh	Hlasovanie	shots/panel.png
10.550	Rodinám	Hlasovanie	shots/families.png
```

3. Normalize all reviewed stills to matching 1920×1080 RGB PNGs. Fill the frame and crop the overflow with `scale=1920:1080:force_original_aspect_ratio=increase:flags=lanczos,crop=1920:1080,format=rgb24`. Use the shot list checker below to build the FFmpeg input after timing the lyrics.

4. Build the lyric overlay `lyrics.ass` from the saved alignment. Run the script from the skill folder with `-I`, since the alignment is connector output. The subtitle is the channel name and the song's date range in Slovak.

```bash
python3 -I scripts/lyrics_ass.py "$run_dir/check/alignment.json" "$run_dir/lyrics.txt" "$run_dir/lyrics.ass" \
  --title "$title" --subtitle "Rapové Novinky  ·  14. – 20. december 2026" \
  --duration "$audio_duration"
```

The script shows one couplet at a time in two rows. The line being rapped is bright and the other is dimmed, a small label names the section (`1. SLOHA`, `REFRÉN`), and the title and subtitle fill the band during the intro and outro. The `[Intro]` tag line is checked against the alignment but not shown as a lyric, since the title card with the channel name covers it until verse one. It prints verse and chorus entries as timing checks. Use the word alignment for topic changes inside a section, even when the same couplet stays on screen. It stops if the aligned text differs from `lyrics.txt` line for line. In that case correct `lyrics.txt` to what was actually sung, or time the overlay by hand, and never show a line that is not in the audio. It also corrects two habits of the aligner: opening syllables placed in the intro and a stretched last word at the end of a section.

5. From the skill folder, check every active lyric entry against the cuts and build the concat file. Use the actual audio duration in seconds. Correct any reported gaps or repeated stills in sections.tsv before rendering. Inspect long lines manually for phrase cuts. A cut at the first sung word is normally 0.08–0.25 seconds after the corresponding lyric highlight.

```bash
python3 -IB scripts/shot_list.py "$run_dir" "$audio_duration"
```

Run the mux from the run folder. Set `audio_file` to the actual local export and use its duration to bound the output. `drawbox` paints the dark band over the bottom quarter and `subtitles` burns the lyrics onto it. The typeface is Avenir Next Condensed from macOS, found through `fontsdir`. On a machine without it, pass `--font` with an installed condensed bold face and point `fontsdir` at its folder.

```bash
audio_file=song.mp3
audio_duration=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$audio_file")
ffmpeg -hide_banner -nostdin -n \
  -f concat -safe 0 -i sections.ffconcat -i "$audio_file" \
  -map 0:v:0 -map 1:a:0 \
  -vf "fps=30,setsar=1,drawbox=x=0:y=806:w=1920:h=274:color=0x0A1428@0.92:t=fill,subtitles=lyrics.ass:fontsdir=/System/Library/Fonts,format=yuv420p" \
  -c:v libx264 -preset fast -tune stillimage -crf 20 -pix_fmt yuv420p \
  -c:a aac -b:a 192k -ar 48000 -ac 2 \
  -t "$audio_duration" -movflags +faststart video.pending.mp4
```

Check with `ffprobe` that `video.pending.mp4` has 1920×1080 H.264 video, AAC audio, and a duration matching the source audio within 0.25 seconds. Decode it with `ffmpeg -v error -xerror -i video.pending.mp4 -f null -` to catch damaged streams. Watch each cut or extract frames on both sides. Confirm a visible image change on each rapped line, including within a single story and on every chorus repeat. Check the shot matches the words and that no image stays up for more than four seconds of continuous vocals. Check the lyrics as well. Extract a frame in the intro, one in each half of a couplet in every section, one at each chorus entry and one in the outro. Each must show the band, the right section label, the couplet being rapped with the correct line highlighted and intact Slovak diacritics (`ľ`, `š`, `č`, `ť`, `ž`, `ý`, `ô`, `ä`). Missing or boxed characters mean the font was not found. Check the first and last frames, then rename the verified file to `video.mp4`.

The lyrics are part of the picture. A toggleable YouTube caption track would need the `youtube.force-ssl` scope, which the uploader does not request. Return to the Download step for thumbnail and chat delivery.

## YouTube upload

Use only in Deploy mode. Use the API uploader on Viktor’s Mac under his macOS account. The Cloud project is `rapove-novinky-uploads`. Its Desktop OAuth client uses the `youtube.upload` and `youtube.readonly` scopes. The script refreshes offline credentials from macOS Keychain (service `slovak-politics-rap.youtube`, account `UCMRc1toI89knx7W_7IXU_Tg`) and checks that `channels.list(mine=true)` returns exactly that ID. A successful `verify` reads channel identity without creating a video. Ordinary uploads require no browser or computer use.

Run from the skill folder. For an upload, first write the final Slovak description below to UTF-8 youtube-description.txt in the run folder, leaving description.txt unchanged. Pass the original title and the absolute paths for that run. Request public visibility for all uploads. Use the returned video ID with `videos.list(part=snippet,status)`. Confirm `snippet.channelId` matches the configured channel, `status.uploadStatus` is `processed`, and `status.privacyStatus` is `public`. Return the watch URL after all three match.

If an upload receipt says private or unlisted, check the live status of that same ID first. For an authorized Studio visibility change, open the existing video’s details, set Visibility to Public, save, then repeat the API check. The current OAuth scopes support upload and verification but cannot edit an existing video’s visibility. If the run is API-only and YouTube keeps the video private, report the video ID, actual visibility and publication blocker. Reuse the same upload on recovery.

```bash
runner="$HOME/Library/Application Support/Rapove Novinky/venv/bin/python"
"$runner" scripts/youtube.py verify
"$runner" scripts/youtube.py upload "$run_dir" --title "$title" --description "$run_dir/youtube-description.txt" --visibility public
"$runner" scripts/youtube.py status "$run_dir"
```

The script also serves G-Funk News through `--channel g-funk-news`. Without that option it uses Rapové Novinky. The `status` command waits for processing, checks the channel and visibility and saves the `youtube` object in run.json. It exits with an error until the video is processed and public. After a dropped connection the upload resumes by itself. If it still stops, repeat the same command.

Retry with the same run path, title, description and visibility. The uploader locks the run and stores the file digest, resumable session or completed receipt under the user-private `~/Library/Application Support/Rapove Novinky/uploads/`. After an interruption it queries that session for the accepted byte range or receipt. If Google reports an expired session after an uncertain transfer, reconcile against the channel’s uploads before starting another. Copy the returned video ID, actual visibility and status into the run record.

For initial setup on another Mac, create the venv at the path above and install `google-auth-oauthlib>=1.2,<2` and `keyring>=25,<27`. Run `"$runner" scripts/youtube.py setup /path/to/desktop-client.json` once with the project’s Desktop client. To renew an existing grant, use `"$runner" scripts/youtube.py setup` without a file. Only setup opens Opera for account consent. The upload and verify commands never open a browser. Keep credential values out of run files, chat and this skill.

On 2026-12-11 Google Cloud confirmed **In production**. The operator’s grant was renewed after that change and verified using a fresh Keychain-backed token refresh. The consent branding uses the [app homepage](https://html.infiniter.tech/rapove-novinky-uploads) and [privacy policy](https://html.infiniter.tech/rapove-novinky-privacy) under the authorized domain `infiniter.tech`. OAuth publishing status and YouTube’s API audit are independent. Unaudited new projects are restricted to private API uploads. [Google OAuth audience](https://support.google.com/cloud/answer/15549945) · [YouTube API upload restrictions](https://developers.google.com/youtube/v3/docs/videos/insert)

Use resumable `videos.insert` with `part=snippet,status`, the verified MP4, and the following metadata.

- `snippet.title` is the original Slovak title, up to 100 characters. `snippet.defaultLanguage` is `sk`. `snippet.categoryId` is `10` for Music.
- `snippet.description` gives the date range, a short Slovak summary, and source URLs from `sources.md`. Include `Politická satira. Hudba, vokály a obal boli vytvorené pomocou AI.`
- `status.privacyStatus` is `public`. Set `status.containsSyntheticMedia` to `true` for the AI-generated music. [YouTube AI disclosure guidance](https://support.google.com/youtube/answer/14328491) · [Video resource fields](https://developers.google.com/youtube/data/reference/rest/v3/videos)

Record the resumable upload session securely and persist the returned video ID immediately. Retry interrupted transfers through the same session. If the final response is lost, check that session before uploading again. When a previous attempt may already have succeeded and can't be reconciled, return the local MP4 and report the uncertain status. Verify the acknowledged upload before reporting success. [Resumable upload protocol](https://developers.google.com/youtube/data/guides/using_resumable_upload_protocol)
