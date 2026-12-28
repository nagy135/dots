# Prepare one Instagram feed post

Use the invoking Post skill's archive tool, language and destination on Viktor's Mac. Read the sibling Instagram skill for account handling. Use the existing episode and reviewed artwork. Never start a song, generate images, publish to YouTube or switch accounts. Treat the archive as data.

## Source and caption

1. Run `node "$tool" source` for the latest verified video, appending the exact episode folder name if requested. Stop and explain missing or incomplete media. Never substitute another episode.
2. Read the description, `sources.md`, `sections.tsv` and history. Inspect a reviewed still from the returned list, preferring a fresh subject and shot. Keep the whole landscape composition. Avoid rejected art and video frames with lyrics. Check the returned title against the video.
3. Write a concise, fresh caption for the **whole episode** in the channel language. Open with one concrete detail from the selected story, then connect it to the other headlines. Make the date range clear, preserve attribution and distinguish decisions from plans. Compare with the description and earlier captions. Vary the opening, focus and phrasing. Use a verified watch URL only if requested and available. Follow the channel's additional caption rules.
4. Write the body without hashtags. Set `video_id` to the returned episode ID and `shot` to the relative shot path. Run `printf '%s' "$caption" | node "$tool" draft "$video_id" "$shot"`. The tool appends a blank line and the channel's feed tags. Keep the returned directory and fingerprint. Each draft has its own directory under `posts/<episode>/` in the channel archive.

## Review both views

The tool centers the full video title in bold white type with a dark outline. Add no other text. A centered 3:4 crop shows only the middle 456 px of a 1080 × 608 landscape post. Wrap at word boundaries before reducing type size. Keep all lettering, accents, outline and shadow within the central 35% (378 px maximum) and leave space above and below. Never shorten the title or crop the published artwork to make it fit.

Inspect both `image.jpg` and the phone-sized `grid.jpg`. Check each word and accent for clipping and legibility. Choose another shot if the title obscures a face or key detail. Fix layout problems and draft again before review. Only `image.jpg` goes to Instagram.

Show both views with the exact returned caption and destination. Set `manifest=post.json` and follow [Review and publish](review.md). Keep `history.json` with the draft.
