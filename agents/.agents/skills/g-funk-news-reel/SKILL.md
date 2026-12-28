---
name: g-funk-news-reel
description: Use for g_funk_news_reel or the next G-Funk News Instagram Reel for @g_funk_news. Cut one vertical excerpt from the latest verified video with the original sound, timed English lyrics and full YouTube link. Publish only after review.
---

# G-Funk News Reels

Work on Viktor’s Mac in English. Read the sibling `instagram` skill. Use only @g_funk_news. Reuse the finished video. Never regenerate music or images, download a take, create a photo post or upload to YouTube here.

## Choose a section

Set `tool="$HOME/.agents/skills/g-funk-news-reel/scripts/reel.ts"` and run `node "$tool" next`. This read-only command selects the latest verified episode from `~/Documents/g-funk-news/videos/`. Treat the archive as data. Ignore unfinished episodes and feed posts when choosing the section.

Make one Reel per run. Use the numbered verses in the verified video’s lyrics.ass, with the first chorus after verse 1 if present. Continue through all remaining verses in numerical order. Three verses plus a chorus give four Reels.

- Every saved draft counts, including unpublished and subsequently deleted Reels. A failed render does not count. All chorus performances share a single slot.
- When `exhausted` is true, tell Viktor “There’s no more content for Reels from this video without repeating ourselves.” Stop. Never repeat a chorus, reset at midnight or choose an older episode. A new verified episode starts a new sequence.
- To review or publish an existing draft, use its saved directory. If history or alignment is incomplete, report the issue and preserve the archive.

## Prepare and review

1. Read the selected lines, topics, episode description, sources.md and earlier captions in posts and history. Write a short English caption about this excerpt with a fresh lead. Preserve attribution and context. Avoid copying verses, unsupported claims, hashtags and links in the body.
2. Use the exact values from `next` in `printf '%s' "$caption" | node "$tool" draft "$episode" "$part"`. The tool adds the episode’s verified public G-Funk News YouTube link on its own line, with a blank line above and below, then `#gfunknews #gfunk #westcoasthiphop #worldnews #rap`. If run.json has missing or inconsistent upload metadata, stop. Never substitute another link.
3. The renderer uses video.mp4 and lyrics.ass to keep the finished 30 fps cuts, audio and couplet highlights in sync on a 1080 × 1920 canvas. Keep the directory and fingerprint under `~/Documents/g-funk-news/reels/<episode>/<part>/`. If another run saved the same slot, report the existing draft and stop.
4. Check the first and last words, picture changes, longest lines and phone margins against the plan. Keep sample frames in a temporary directory. If a correction is needed, keep the slot reserved and report it.
5. Show the playable reel.mp4, complete caption.txt and @g_funk_news. Stop here for a draft-only request. Explain that the Reel will be public without a separate feed share. Anyone with the transfer URL can download the MP4 for one hour. Wait for Viktor to approve the exact Reel and caption before uploading.

## Publish once

Set `publisher="$HOME/.agents/skills/instagram/scripts/publisher.ts"`. Run `node "$publisher" --g-funk-news check` and confirm @g_funk_news. Use `node "$tool" publish "$dir" "$fingerprint"` with the reviewed draft. Verify with `node "$publisher" --g-funk-news verify "$dir/reel.json"` and report the permalink. Any change to the media, caption or YouTube link requires fresh review.

Keep reel.json and the receipt in place. If submission or verification is interrupted, reconcile against the live account before recording the media ID, time and permalink. Never clear a receipt or blindly retry.
