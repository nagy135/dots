---
name: g-funk-news-post
description: Use for g_funk_news_post or a G-Funk News Instagram feed post. Turn a verified episode into one titled landscape JPEG and a fresh English caption for @g_funk_news. Keep local history and publish only after review.
---

# G-Funk News feed post

When a new T3 thread starts with this skill, first call `t3_thread_update({action: "rename", title: "post: G-funk news"})` and verify the returned title. Leave existing threads and follow-ups unchanged.

Work in English, including all audience-facing content.

Use only @g_funk_news and `~/Documents/g-funk-news/` on Viktor's Mac. Prefer a story and shot that have not appeared on the feed. Keep uncertainty clear in the English caption.

Read and follow [the post workflow](../news-workflows/post.md) and [review and publication](../news-workflows/review.md). Resolve links from this skill’s real directory. Read [Instagram](../instagram/SKILL.md) for account handling before publishing. Set these variables in every shell call that uses them, including after approval.

```sh
tool="$HOME/.agents/skills/g-funk-news-post/scripts/archive.ts"
publisher="$HOME/.agents/skills/instagram/scripts/publisher.ts"
ig=(node "$publisher" --g-funk-news)
```
