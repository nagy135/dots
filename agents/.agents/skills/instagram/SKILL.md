---
name: instagram
description: Prepare and publish approved Instagram feed photos and Reels for Viktor’s @rapove_novinky and @g_funk_news through Meta’s API on his Mac.
---

# Instagram

Use Meta Unified Login on Viktor’s Mac. Never request a token in chat, print it or store it in the archive. Each account has its own macOS Keychain entry. The publisher checks the Instagram ID and username before upload and again before publication.

- For @g_funk_news use `$g-funk-news-post` or `$g-funk-news-reel`. Use `--g-funk-news` before the publisher action. The service is `G-Funk News Publisher`.
- For @rapove_novinky use `$rapove-novinky-post` or `$rapove-novinky-reel`. The unflagged publisher uses `Rapove Novinky Publisher` for compatibility.
- If the destination is unclear, resolve it before drafting. Never route a failed account check to another account. For archived posts and Reels use the selected skill’s draft and publish commands so history stays intact.

Set `publisher="$HOME/.agents/skills/instagram/scripts/publisher.ts"`. Run `node "$publisher" --g-funk-news check` for G-Funk News or `node "$publisher" check` for Rapové Novinky. If authorization expires, renew only that account in [Meta’s app dashboard](https://developers.facebook.com/apps/2091293284915704/dashboard) with profile and publishing access. Never fall back to browser posting without Viktor’s approval.

## Standalone JPEG

1. Set the shell array `ig=(node "$publisher" --g-funk-news)` for @g_funk_news or `ig=(node "$publisher")` for @rapove_novinky.
2. In a private directory create a draft with `printf '%s' "$caption" | "${ig[@]}" draft post.json photo.jpg`. Record the returned fingerprint. Use `"${ig[@]}" preview post.json` to recheck it.
3. Show the image, exact caption and destination. Explain that the JPEG will be downloadable by anyone with a temporary relay URL for one hour and the Instagram post will be public. Wait for Viktor to approve the exact post before uploading or publishing it.
4. After approval, run `"${ig[@]}" publish post.json relay "$fingerprint"`. Use the fingerprint from the reviewed draft. If the contents change, get fresh approval. The Mac needs access to the private file relay. The publisher verifies the hosted file, waits for Meta to process the container, and submits it once.
5. Run `"${ig[@]}" verify post.json` and report the Instagram permalink. If a submission times out or a receipt exists, verify the account and recent posts before considering any retry. Never remove a receipt to force a retry. If the relay upload succeeded and only the download check failed, use the same URL in place of `relay` after resolving the error. Do not upload another copy.
