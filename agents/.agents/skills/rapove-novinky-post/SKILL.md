---
name: rapove-novinky-post
description: Make one Slovak Instagram feed post for @rapove_novinky from the latest completed rapove-novinky-generate video or a specific archived episode. Reword its summary, center the video title on a reviewed still and keep a local posting history.
---

# Rapové novinky on Instagram

When a new T3 thread starts with this skill, first call `t3_thread_update({action: "rename", title: "post: Rapové novinky"})` and verify the returned title. Leave existing threads and follow-ups unchanged.

Always communicate with Viktor in English, including progress updates, questions, approval requests, spoken notifications and final replies. Keep the image title and Instagram caption in Slovak. When showing Slovak content in chat, introduce and explain it in English.

Use only @rapove_novinky and `~/Documents/rapove-novinky/` on Viktor's Mac. Reuse a still deliberately or after all have been used. Keep the original artwork clean. Check Slovak accents. Avoid copied sentences, recycled hooks, source lists and claims that a local-only video is live on YouTube. Record later deletions locally and keep the original caption, image, ID and link.

Read and follow [the post workflow](../news-workflows/post.md) and [review and publication](../news-workflows/review.md). Resolve links from this skill’s real directory. Read [Instagram](../instagram/SKILL.md) for account handling before publishing. Set these variables in every shell call that uses them, including after approval.

```sh
tool="$HOME/.agents/skills/rapove-novinky-post/scripts/archive.ts"
publisher="$HOME/.agents/skills/instagram/scripts/publisher.ts"
ig=(node "$publisher")
```
