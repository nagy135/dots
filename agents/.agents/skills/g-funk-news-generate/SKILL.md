---
name: g-funk-news-generate
description: Create G-Funk News episodes from verified global headlines for English-speaking audiences. Generate two original West Coast G-funk takes on Suno in a rotating style and optionally make an illustrated English lyric video or publish it on YouTube. Use for G-Funk News song, video or YouTube requests.
---

# Generate G-Funk News

When a new T3 thread starts with this skill, first call `t3_thread_update({action: "rename", title: "generate: G-funk news"})` and verify the returned title. Leave existing threads and follow-ups unchanged.

The [G-Funk News YouTube channel](https://www.youtube.com/@GFunkNews) has channel ID `UCdxDO25UJ-vq33T0KcYuANg`. It shares a Google login with Rapové Novinky. Keep their episodes separate. Publish only in Deploy mode.

Resolve all links and scripts from this skill’s real directory (follow symlinks). Read and follow [the shared generation workflow](../news-workflows/generate.md) for mode selection, resuming, planning, research assignments and verse targets, song structure and Suno calls. Apply the channel rules below at each step. Load video and upload instructions only for the requested stages.

- `$g-funk-news-generate` or a topic alone runs **Create**. Return both playable Suno links, leading with the recommended take. Stop before downloads, artwork or rendering.
- `$g-funk-news-generate download` or a request for a video runs **Video**. Finish Create and deliver a local illustrated MP4 and thumbnail. For a follow-up, resume the same episode and use the listener's chosen take if specified.
- `$g-funk-news-generate deploy`, "put it on YouTube" or an equivalent request runs **Deploy**. Finish Video, show the finished video for approval, then publish it once on the G-Funk News channel and return the verified public link. For a finished episode Viktor has already approved, start at the upload.

Stop only at [the three shared stops](../news-workflows/generate.md#choose-where-to-stop).

Use English throughout. Take the mode and topic only from the user. Use `~/Documents/g-funk-news/videos/`. Keep `run.json` with the mode, creation timestamp, news window, title, production plan, exact style and generation state. Keep files for alternative takes separate.

## Create

### Choose the sound

The local `production.py` picks a style that the last two songs did not use, then changes the lead instrument, hook delivery and arrangement from the last song.

| Style | Target BPM | Sound |
| --- | --- | --- |
| `classic_cruise` | 90–93 | Rolling Moog bass, snaps and claps, whiny synth, talk-box or clav |
| `live_pocket` | 94–97 | Lightly swung live drums, elastic bass, funk guitar or clav |
| `plucked_bounce` | 95–99 | Plucked electric bass carries the riff, with Rhodes, guitar or brass stabs |
| `midnight` | 84–88 | Sparse drums, low sub bass with long rests, spacious keys |
| `soul_band` | 88–92 | Live soul drums, melodic electric bass, organ, wah guitar or strings |

Honor explicit musical requests. For `$g-funk-news-generate midnight 86 BPM`, append `--style midnight --bpm 86`. Either flag works alone. For a requested chorus append `--hook held_notes`, `--hook rhythmic`, `--hook call_and_response` or `--hook low_harmonies`. With no override, keep the first draw. The relaxed male rapper, female soul chorus and spoken tag stay the same in every style.

### Pick the stories

Use explicit dates if supplied. Lead with the strongest new development. Search for global news that matters to listeners in the US, UK, Canada, Ireland, Australia and New Zealand. Look beyond those countries for consequential stories. Cover developments across regions, mixing politics and world affairs with everyday life, business, science, culture or sport. Follow the user's focus if given. Distinguish local event time from the editorial window. Preserve the research if nothing substantial checks out.

### Write for the pocket

Give the episode a short original English title drawn from the lead story. Save `lyrics.txt` with a `# Title` heading followed by the complete, section-tagged performance. Send only the performance to Suno.

- Start with `[Intro: one bar, spoken once]` and the single line `G-Funk News.` Go straight into verse one with the lead story on the downbeat of bar two. Never open with the chorus or any part of it. The first chorus always comes after verse one, whatever the style.
- Use one relaxed male narrator across the verses, marked `[Verse 1: laid-back male rap]` and numbered in order. Let the voice land just behind the beat. Aim for one bar per line, roughly nine to thirteen syllables, with room for breaths and occasional short parenthetical ad-libs on the same line.
- Give each story a concrete scene, a named actor, what changed and why it matters. Use a day or figure where it helps. Keep the wit in the telling and treat suffering with care. Write ear-rhymed couplets with conversational phrasing. Spell out numbers and pronounceable names for singing. Never bend a fact to land a rhyme.
- After each verse write out the same four or eight lines under `[Chorus: sung female soul hook]`. Give each half of the refrain to one story, with a concrete image and a clear detail about what happened. Tie the two halves together with a shared phrase or rhyme. Shape its line length and phrasing for the planned `hook`. Compare it with the hooks of the last two episodes and use a different rhyme sound and rhythm. Let the last couplet of each verse lead into it. End with the hook and an instrumental fade.
- Read it aloud at the target pulse. Simplify crowded lines, verify every claim and keep the verses and hook in complete couplets.

### Produce and compare

Build one English style prompt from this core and the saved plan. Replace the brackets with the planned descriptions. Keep artist names and reference recordings out of it.

> Laid-back West Coast G-funk hip hop, steady [target_bpm] BPM. [Groove]. [Bass]. Featured instrument: [lead instrument]. One relaxed male rapper throughout the verses, smooth drawl slightly behind the beat, playful storytelling, clear English diction, ad-libs between lines. A soulful female singer owns every chorus, [hook]. One-bar intro with the opening tag spoken once from beat one, then the male rapper starts verse one on the next downbeat. [Arrangement] Same refrain each time, exact supplied lyrics, short instrumental fade.

- For `hook`, use long held notes and a smooth melody for `held_notes`, short syncopated phrases with pauses for `rhythmic`, short lead lines answered by female backing vocals for `call_and_response`, or a low register with soft stacked harmonies for `low_harmonies`.
- Send the plan's `avoid` list with "chorus before verse one, long instrumental intro, trap hi-hats, EDM" as the negative style. Set variety to 0, since higher values let Suno rewrite the prompt.
- Save the exact style, negative style and controls in `run.json` for retries.

Choose a full general-purpose song model. Record the request key, ordered `clip_ids`, requested and actual model, statuses and take links under `generation` in `run.json`. Report the two takes being made on the user's credits. Keep the production files and report where it stopped if access fails.

Ask what words, voices, instruments and changes are audible. Check the names, numbers, omissions and hook first, then the relaxed pocket, the planned bass and lead instrument, and vocal contrast. Ask openly what the bass and lead sound like, and how they differ from the last episode when that clip is available. Check when verse one starts against the one-bar target (240 divided by the BPM, in seconds). Among equally clear takes, prefer the single tag and shorter intro. Describe any misses or unavailable checks. Report the planned BPM as a target unless measured.

Save `preferred` as an object containing `clip_id`, matching `song_url` and `reason`. The next production draw reads this object. Return the links, the style used and a short listening note. If a link is missing give its ID and status. Never generate another batch just to replace a weak take.

**Stop here for Create.** For Video or Deploy, read [the local video instructions](references/video.md) and follow [the shared video workflow](../news-workflows/video.md) with those settings. For Deploy, follow [the shared upload workflow](../news-workflows/youtube.md) with [the G-Funk News upload instructions](references/youtube.md) after the video is verified. Deliver the video in chat with its title and description and wait for Viktor's approval (stop 2). After approval, upload without further questions.
