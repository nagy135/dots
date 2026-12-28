---
name: g-funk-news-reel
description: Use for g_funk_news_reel or the next G-Funk News Instagram Reel for @g_funk_news. Cut one vertical excerpt from the latest verified video with the original sound, timed English lyrics and full YouTube link. Publish only after review.
---

# G-Funk News Reels

Work in English, including all audience-facing content.

Use only @g_funk_news and `~/Documents/g-funk-news/` on Viktor's Mac. Keep all links out of the caption body. Use only the verified G-Funk News upload for the footer.

Read and follow [the reel workflow](../news-workflows/reel.md) and [review and publication](../news-workflows/review.md). Resolve links from this skill’s real directory. Read [Instagram](../instagram/SKILL.md) for account handling before publishing. Set these variables in every shell call that uses them, including after approval.

```sh
tool="$HOME/.agents/skills/g-funk-news-reel/scripts/reel.ts"
publisher="$HOME/.agents/skills/instagram/scripts/publisher.ts"
ig=(node "$publisher" --g-funk-news)
```
