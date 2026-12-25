---
name: instagram
description: Prepare and publish a single JPEG feed post or approved Rapové novinky Reel for Viktor’s @rapove_novinky through Meta’s official API on his Mac when he asks to post on Instagram.
---

# Instagram

Use only @rapove_novinky. Never print the token or request it in chat. The publisher reads the Rapove Novinky Publisher entry from macOS Keychain. It uses Meta Unified Login and checks both Instagram ID and username.

1. Set `publisher="$HOME/.agents/skills/instagram/scripts/publisher.ts"` and run `node "$publisher" check`. If authorization expired, renew it for this account in [Meta’s app dashboard](https://developers.facebook.com/apps/2091293284915704/dashboard) with only profile and publishing access. Never fall back to browser posting without Viktor's approval.
2. For Reels, follow `$rapove-novinky-reel` for the MP4, review, archive and publishing commands. The same account check and approval rule apply. For photos, prepare a JPEG and caption as requested. In a private working directory create a new draft with `printf '%s' "$caption" | node "$publisher" draft post.json photo.jpg`. Record the returned fingerprint. Use `node "$publisher" preview post.json` to recheck it.
3. Show the image, exact caption and destination. Explain that the JPEG will be downloadable by anyone with a temporary relay URL for one hour and the Instagram post will be public. Wait for Viktor to approve the exact post before uploading or publishing it.
4. After approval, run `node "$publisher" publish post.json relay "$fingerprint"`. Use the fingerprint from the reviewed draft. If the contents change, get fresh approval. The Mac needs access to the private file relay. The publisher verifies the hosted file, waits for Meta to process the container, and submits it once.
5. Report the Instagram permalink. If a submission times out or a receipt exists, verify the account and recent posts before considering any retry. Never remove a receipt to force a retry. If the relay upload succeeded and only the download check failed, use the same URL in place of `relay` after resolving the error. Do not upload another copy.
