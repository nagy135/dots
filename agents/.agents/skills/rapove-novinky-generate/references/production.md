# Production and upload

## Rapové video

Follow [the shared video workflow](../../news-workflows/video.md). Limit the run to one download credit for the selected song. Before rendering, save `description.txt` as a standalone Slovak summary of this video's actual contents, even for a local-only export. Include the title, exact news window, all topics, important figures and attribution. Keep URLs in sources.md. For YouTube, build a separate youtube-description.txt from this summary and the required sources and disclosure.

Cut from the intro to the first sung line and hold during instrumental breaks and the outro. Aim for 2–3 seconds per illustration during verses and choruses. Keep the palette and editorial collage style consistent. Plan at least three complementary views per sustained story. For example, a vote can move from the chamber to a voting panel to the people affected. Never change news subjects just to vary the image. Inspect the entire frame at normal viewing size and zoom in on text, faces, hands, signage and recognizable places as needed. Check for misspelled Slovak, garbled or duplicated details, impossible anatomy or geometry and misleading imagery. Edit or regenerate flawed images and review each replacement. Keep unique filenames for every revision.

Example `sections.tsv` with sample cues to replace with performed times

```text
start_s	opening words	topic	image
0.000	Rapové novinky	Úvod	shots/studio.png
5.100	V parlamente	Hlasovanie	shots/chamber.png
7.740	Za návrh	Hlasovanie	shots/panel.png
10.550	Rodinám	Hlasovanie	shots/families.png
```

Use a Slovak date range such as `14. – 20. december 2026`.

From the skill folder, use the inputs and duration defined in the shared guide.

```sh
band_color=0x0A1428
python3 -I scripts/lyrics_ass.py "$alignment" "$lyrics" "$run_dir/lyrics.ass" \
  --language sk --title "$title" --subtitle "Rapové Novinky  ·  $window" --duration "$audio_duration"
```

The script prints section entries for timing checks. It corrects misplaced opening syllables and stretched last words. Check every cut against the words. Inspect the first and last frames, each chorus entry, both halves of a couplet in every section and the title cards. Check labels (`1. SLOHA`, `REFRÉN`) and Slovak diacritics (`ľ`, `š`, `č`, `ť`, `ž`, `ý`, `ô`, `ä`). Missing or boxed characters mean the font was not found. Use burned-in lyrics only. A toggleable YouTube caption track would need the `youtube.force-ssl` scope, which the uploader does not request.

Save the reviewed illustration for the chorus’s lead story, without the lyric band, as `thumbnail.png`. Embed `video.mp4` in chat with that thumbnail as its poster. If the chat cannot set a poster, show the thumbnail beside the playable video. If embedding is unavailable, link both files by absolute path. Then record `video_verified_at` as specified in the shared guide. This makes the video available to `$rapove-novinky-post` and `$rapove-novinky-reel`.

## YouTube upload

Use only in Deploy mode. Use the API uploader on Viktor’s Mac under his macOS account. The Cloud project is `rapove-novinky-uploads`. Its Desktop OAuth client uses the `youtube.upload` and `youtube.readonly` scopes. The script refreshes offline credentials from macOS Keychain (service `slovak-politics-rap.youtube`, account `UCMRc1toI89knx7W_7IXU_Tg`) and checks that `channels.list(mine=true)` returns exactly that ID. A successful `verify` reads channel identity without creating a video. Ordinary uploads require no browser or computer use.

Follow [the shared upload workflow](../../news-workflows/youtube.md). Run from the skill folder with the original title and absolute paths. Write the final Slovak description below in UTF-8. Use the default Rapové Novinky channel for every command.

```bash
runner="$HOME/Library/Application Support/Rapove Novinky/venv/bin/python"
"$runner" scripts/youtube.py verify
"$runner" scripts/youtube.py upload "$run_dir" --title "$title" --description "$run_dir/youtube-description.txt" --visibility public
"$runner" scripts/youtube.py status "$run_dir"
```

If an upload receipt says private or unlisted, check the live status of that same ID first. For an authorized Studio visibility change, open the existing video’s details, set Visibility to Public, save, then repeat the API check. The current OAuth scopes support upload and verification but cannot edit an existing video’s visibility. If the run is API-only and YouTube keeps the video private, report the video ID, actual visibility and publication blocker. Reuse the same upload on recovery.

Receipts are stored under the user-private `~/Library/Application Support/Rapove Novinky/uploads/`. The uploader locks the run and stores the file digest, resumable session or completed receipt there. The upload command checks the session automatically on retry.

For initial setup on another Mac, create the venv at the path above and install `google-auth-oauthlib>=1.2,<2` and `keyring>=25,<27`. Run `"$runner" scripts/youtube.py setup /path/to/desktop-client.json` once with the project’s Desktop client. To renew an existing grant, use `"$runner" scripts/youtube.py setup` without a file. Only setup opens Opera for account consent. The upload and verify commands never open a browser. Keep credential values out of run files, chat and this skill.

On 2026-12-11 Google Cloud confirmed **In production**. The operator’s grant was renewed after that change and verified using a fresh Keychain-backed token refresh. The consent branding uses the [app homepage](https://html.infiniter.tech/rapove-novinky-uploads) and [privacy policy](https://html.infiniter.tech/rapove-novinky-privacy) under the authorized domain `infiniter.tech`. OAuth publishing status and YouTube’s API audit are independent. Unaudited new projects are restricted to private API uploads. [Google OAuth audience](https://support.google.com/cloud/answer/15549945) · [YouTube API upload restrictions](https://developers.google.com/youtube/v3/docs/videos/insert)

Use resumable `videos.insert` with `part=snippet,status`, the verified MP4, and the following metadata.

- `snippet.title` is the original Slovak title, up to 100 characters. `snippet.defaultLanguage` is `sk`. `snippet.categoryId` is `10` for Music.
- `snippet.description` gives the date range, a short Slovak summary, and source URLs from `sources.md`. Include `Politická satira. Hudba, vokály a obal boli vytvorené pomocou AI.`
- `status.privacyStatus` is `public`. Set `status.containsSyntheticMedia` to `true` for the AI-generated music. [YouTube AI disclosure guidance](https://support.google.com/youtube/answer/14328491) · [Video resource fields](https://developers.google.com/youtube/data/reference/rest/v3/videos)
