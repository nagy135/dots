# YouTube upload

Follow [the shared upload workflow](../../news-workflows/youtube.md) in Deploy mode only.

The channel is [G-Funk News](https://www.youtube.com/@GFunkNews), ID `UCdxDO25UJ-vq33T0KcYuANg`. The uploader is shared with Rapové Novinky. Always pass `--channel g-funk-news`, because the default is the Slovak channel. The script stops if the account it reaches is not the chosen channel.

## Prepare

`run_dir` is the episode folder itself. The chosen take's `video.mp4`, `description.txt`, `sections.tsv`, `shots/` and `run.json` must sit directly in it. Work out the absolute path once and reuse it, since the upload receipt is tied to that path.

Write `youtube-description.txt` in English, at most 5,000 bytes. Leave `description.txt` unchanged. Use this order.

1. `<Title> • G-Funk News • <date range>`
2. Two sentences naming both chorus stories and the number of stories, ending with "set to West Coast G-funk".
3. Chapters taken from the section starts in `sections.tsv`, rounded down to whole seconds. Start at `0:00`. YouTube needs at least three chapters of ten seconds or more, so fold a short chorus into the verse next to it. Name the stories in each verse.
4. Attributions and responses for disputed claims, and any uncertainty the lyrics leave out. End with "Figures reflect reporting during the week of the song."
5. "The music, vocals and illustrations were generated with AI. The illustrations are artistic interpretations of the news."
6. `Sources by story`, then each story's name with one or two links from `sources.md`. Use only pages that were opened and read.

Make the titled thumbnail from the best clean lead-story still.

```sh
scripts/thumbnail.sh "$run_dir/thumbnail.png" "$title" "$run_dir/youtube-thumbnail.jpg"
```

Look at the thumbnail and read the description once before uploading.

## Upload and check

Run from the skill folder.

```sh
runner="$HOME/Library/Application Support/Rapove Novinky/venv/bin/python"
"$runner" -B scripts/youtube.py --channel g-funk-news verify
"$runner" -B scripts/youtube.py --channel g-funk-news upload "$run_dir" --title "$title" --description "$run_dir/youtube-description.txt"
"$runner" -B scripts/youtube.py --channel g-funk-news status "$run_dir" --thumbnail "$run_dir/youtube-thumbnail.jpg"
```

Run the upload in the background and wait for its completion notice. It is public by default and a slow connection can take over ten minutes. Use the song title alone as the video title, up to 100 characters.

## Known limits

- **Custom thumbnail:** as of 2026-12-28 YouTube refuses it with `forbidden` until Viktor verifies the channel's phone number at [youtube.com/verify](https://www.youtube.com/verify). Until then YouTube picks a frame. Report the refusal in one line and link the prepared image. It does not block publishing. After verification, run `status` again with `--thumbnail`.
- **AI label:** the upload declares synthetic media. The API never returns that field, so report it as sent. Studio showed "Yes, AI was used" for the first episode uploaded this way.
- **Later edits:** the saved permission covers uploading, thumbnails and reading. Changing a published title, description or visibility has to be done in YouTube Studio.
- **Lost access:** if Google declines the token refresh, run `"$runner" scripts/youtube.py --channel g-funk-news setup`. It opens Opera, where Viktor must pick the G-Funk News channel. Credentials stay in macOS Keychain under `g-funk-news.youtube`. Never print them.

Receipts are kept in `~/Library/Application Support/G-Funk News/uploads/`. For a new Mac, use `--channel g-funk-news` for setup too. Follow the shared client setup notes in the Rapové Novinky [production guide](../../rapove-novinky-generate/references/production.md#youtube-upload).
