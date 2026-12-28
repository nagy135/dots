# Review and publish an archived Instagram draft

Use the invoking skill's `tool` and `ig` shell array. Follow the sibling Instagram skill for account handling. Use the archive wrapper for draft and publish so history stays intact. Never use the standalone JPEG path for an archived draft.

1. Show the media, complete final `caption.txt` including its footer, and exact @username. Stop for a draft-only request.
2. Explain that publication is public, and anyone with the temporary transfer URL can download the media for one hour. Only the transfer URL expires. Reels have no separate feed share. Wait for Viktor to approve this exact media, caption and destination before uploading.
3. In every shell call that needs them, set `dir` and `fingerprint` to the reviewed draft's directory and fingerprint. Use `manifest=post.json` for a photo and `manifest=reel.json` for a Reel. If any reviewed content changes, require fresh review and approval. For Reels this includes the episode link.
4. After approval, run `"${ig[@]}" check`. Confirm the expected account. Stop on mismatch or failure. Never switch accounts.
5. Publish once with `node "$tool" publish "$dir" "$fingerprint"`. The publisher writes a receipt before final submission. Keep the returned media ID and permalink.
6. Run `"${ig[@]}" verify "$dir/$manifest"`. This reads the live media through Meta and checks the ID, username and full caption. Compare its permalink and media ID with the publish result. Report the verified live permalink only when they agree.

Preserve drafts, history and receipts, including records of later deletions. If submission or verification is interrupted or anything disagrees, report the uncertainty and check the receipt and live account first. Reconcile the media ID, publication time and permalink only after verification. Never clear a receipt, force a retry or treat an uncertain submission as published.
