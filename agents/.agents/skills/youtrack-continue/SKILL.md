---
name: youtrack-continue
description: Catch up on one YouTrack issue and say what to do next. Takes an issue ID or link, e.g. "bmwr-119 CMS testing | internal feedback". Without an argument, it infers the issue from the thread, branch name, commits or PR/MR. Reads the issue and ALL its comments, focuses on what is new since the user last acted, explains where the issue stands and proposes the next step with a concrete solution approach. Read-only, with no code edits and no YouTrack writes. Use when the user says youtrack-continue, "continue on <issue>", "sync up with <issue>" or "what's next on <issue>".
---

# YouTrack Continue

Sync up with one YouTrack issue, explain where it stands now, and propose the next step. This skill **analyzes only**. It never changes code, files or YouTrack.

## Input

`$ARGUMENTS` holds the issue as an ID, a link or an ID followed by its title, for example:

- `bmwr-119 CMS testing | internal feedback`
- `https://agile.sensory-minds.com/issue/BMWR-119`
- `BMWR-119`

Extract the issue ID with the pattern `[A-Za-z][A-Za-z0-9_]*-\d+` and uppercase it (`BMWR-119`). Ignore the trailing title; it is only a hint for you.

### No argument: infer the issue from context

`$ARGUMENTS` may be empty. The thread you run in has usually been working on a task already, so work out which issue it is. Check these sources in order, cheapest first:

1. **This conversation.** Look for issue IDs or YouTrack links the user pasted, task descriptions and earlier skill runs.
2. **The branch name**, from `git branch --show-current`, for example `feature/BMWR-119-cms-filters` or `bmwr-119`.
3. **Recent commits on this branch**, from `git log -15 --format='%h %s%n%b'`. Look for IDs in the subjects, scopes, bodies or trailers.
4. **The open PR/MR for the branch**, from `gh pr view` or `glab mr view` when available. Look for IDs in the title, description and source branch.

An issue ID matches `[A-Za-z][A-Za-z0-9_]*-\d+`. Ignore look-alikes such as `utf-8`, `sha-256`, version strings and dates.

- **One clear candidate:** use it. State in one line where it came from, e.g. `Using BMWR-119 (from branch feature/bmwr-119-cms-filters).`, then continue.
- **Several candidates:** if one clearly dominates (the branch name, or the issue the thread has been working on), use it and name the others in that line. Otherwise list the candidates and their sources and ask which one.
- **No candidate:** ask for the issue ID or YouTrack link, then stop. Do not guess from the subject matter alone.

## Steps

1. **Load the tools.** If the YouTrack MCP tools are deferred, load them in one ToolSearch call:
   `select:mcp__youtrack__get_current_user,mcp__youtrack__get_issue,mcp__youtrack__get_issue_comments`

2. **Read the issue.** In parallel, call:
   - `get_current_user`, to tell the user's own actions apart from other people's;
   - `get_issue` with `recentCommentsCount: 0`, for the summary, description, State, Assignee, Priority, Type, tags, links and attachments.

3. **Read ALL comments, with no partial threads.** Call `get_issue_comments` with `limit: 10` and `offset: 0`. Keep adding 10 to the offset until a page returns fewer than 10 comments. The newest activity is on the last page, so missing it defeats the point of this skill. `createdAt` and `updatedAt` are epoch **milliseconds**. Convert them to dates in the user's time zone (Europe/Berlin unless known otherwise).

4. **Follow up only on what matters.**
   - Linked issues (subtask, depends on, duplicates, relates to): call `get_issue` only when a recent comment or the next step depends on them.
   - Image attachments on recent comments: look at them only if the ask cannot be understood from the text.
   - If the issue appears to concern the repository in the current working directory, you may **read** code (Grep, Read or `git log`) to ground the proposal in real files. Do not edit anything.

5. **Establish the timeline.**
   - Find the user's **last action**: their last comment or authored change.
   - Everything by others **after** that point is **new**. If the user never acted on the issue, treat the last ~5 comments and the description as the baseline.
   - If the issue's `updatedAt` is newer than its newest comment, a field changed (state, assignee and so on). Note this without inventing a reason.
   - Decide **whose move it is**: on the user (an unanswered ask, feedback to implement or a bug reported back) or on someone else (waiting for review, testing, a client decision).

6. **Work out the next step.** Turn every open ask into concrete work:
   - What exactly is requested. Quote or tightly paraphrase the comment and name who asked and when.
   - Whether earlier comments already resolved it, contradict it or left it ambiguous.
   - A proposed solution: the approach, where it likely lives (file, component, CMS collection or config if you checked the code) and any risks or trade-offs.
   - Anything that needs clarification first. Give the question to ask and whom to ask.
   If several asks are open, order them by dependency, then by urgency.

## Output

Keep it tight and scannable. Use this structure:

```
**BMWR-119 — CMS testing | internal feedback** · Open · Minor · assignee v.nagy
https://agile.sensory-minds.com/issue/BMWR-119

**What this is about** — 2–3 sentences on the issue's goal and the current state.

**New since your last action (<date>)**
- a.juettner (12-11): **"make the Stammseiten/Alle Seiten buttons independent of filters and search"**
- u.kurakh (12-12): confirms spacing fix on staging, OK
(or: "Nothing new since your last comment on <date> — ball is with <login>.")

**Whose move:** yours / <login>'s — one line why.

**Next step**
1. <concrete action> — <proposed solution, where in the code, trade-offs>
2. …

**Open questions** (only if any) — the question and whom to ask.

**Draft reply** (only if a reply is due) — short text in the user's voice, ready to paste.
```

Formatting rules:
- Put the issue link on its own line as a **bare URL** (`https://agile.sensory-minds.com/issue/<ID>`), not a Markdown link.
- Refer to people by their YouTrack login and to the user as "you". **Bold** the explicit asks.
- Do not repeat the whole history. Mention older comments only where they explain or change a new ask.
- If something may have been handled outside YouTrack (a deploy, chat or a daily), say so in one line instead of assuming either way.
- Never invent requirements, decisions or quotes. Say when something is unclear.

## Rules

- **Read-only.** Do not edit, create or delete files and do not run commands that change state. Do not post comments, change fields, log work or touch tags in YouTrack. Any reply is a draft for the user to post.
- Do not start implementing after the analysis, even if the next step is obvious. End with the proposal; the user decides.
- Respect the org's confidentiality rules. Summarize client content and do not quote long passages or personal data unnecessarily.
