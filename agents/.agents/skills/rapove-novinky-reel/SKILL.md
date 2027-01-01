---
name: rapove-novinky-reel
description: Make the next short vertical Instagram Reel for @rapove_novinky from the latest completed Rapové Novinky video. Cut directly from the verified MP4 with its original sound, image changes and timed Slovak lyrics. Track every verse and one chorus across threads and publish only after approval.
---

# Rapové novinky Reels

When a new T3 thread starts with this skill, first call `t3_thread_update({action: "rename", title: "reel: Rapové novinky"})` and verify the returned title. Leave existing threads and follow-ups unchanged.

Always communicate with Viktor in English, including progress updates, questions, approval requests, spoken notifications and final replies. Keep the lyrics, on-screen text and Instagram caption in Slovak. When showing Slovak content in chat, introduce and explain it in English.

Use only @rapove_novinky and `~/Documents/rapove-novinky/` on Viktor's Mac. Check Slovak diacritics on the vertical preview. Keep the reviewed video and both lines of the lyric band in sync.

Read and follow [the reel workflow](../news-workflows/reel.md) and [review and publication](../news-workflows/review.md). Resolve links from this skill’s real directory. Read [Instagram](../instagram/SKILL.md) for account handling before publishing. Set these variables in every shell call that uses them, including after approval.

```sh
tool="$HOME/.agents/skills/rapove-novinky-reel/scripts/reel.ts"
publisher="$HOME/.agents/skills/instagram/scripts/publisher.ts"
ig=(node "$publisher")
```
