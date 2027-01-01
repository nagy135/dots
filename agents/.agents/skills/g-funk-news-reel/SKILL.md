---
name: g-funk-news-reel
description: Use for g_funk_news_reel or the next G-Funk News Instagram Reel for @g_funk_news. Cut one vertical excerpt from the latest verified video with the original sound, timed English lyrics and full YouTube link. Publish only after review.
---

# G-Funk News Reels

When a new T3 thread starts with this skill, first call `t3_thread_update({action: "rename", title: "reel: G-funk news"})` and verify the returned title. Leave existing threads and follow-ups unchanged.

Work in English, including all audience-facing content.

Use only @g_funk_news and `~/Documents/g-funk-news/` on Viktor's Mac. Keep all links out of the caption body. Use only the verified G-Funk News upload for the footer.

Read and follow [the reel workflow](../news-workflows/reel.md) and [review and publication](../news-workflows/review.md). Resolve links from this skill’s real directory. Read [Instagram](../instagram/SKILL.md) for account handling before publishing. Set these variables in every shell call that uses them, including after approval.

```sh
tool="$HOME/.agents/skills/g-funk-news-reel/scripts/reel.ts"
publisher="$HOME/.agents/skills/instagram/scripts/publisher.ts"
ig=(node "$publisher" --g-funk-news)
```

## Choose tags for this Reel

After `next`, use the selected lines, opening shot and sources to pick three distinct, searchable tags for the story this excerpt leads with. Prefer names of people, teams, events, places or specific subjects. Check spelling against the sources. Avoid unrelated trends, generic filler and tags for stories only covered elsewhere in the episode. Choose afresh for each cut.

Set `topic_tags` to three bare words without `#`, using CamelCase for multiword names. For a Reel about Bronny guarding LeBron, for example, use `topic_tags=(NBA LeBronJames BronnyJames)`. Pass these as separate arguments to the shared draft command. The tool supplies `#gfunk #rapnews` and appends the three topic tags after the YouTube link. Check all five in the caption before review. Keep the saved tags when resuming an existing draft.
