---
name: youtrack-inbox
description: Scan the YouTrack issues the user is involved in (assigned, reported, mentioned, commented), read ALL comments on each, and start with a fixed HTML header widget (aging timeline + who owes whom, every dot and box a clickable link to its issue) rendered by render_widget.py and shown inline, then report ONLY the items that actually need the user's attention, each with a link. FYI, resolved and waiting-on-others issues are analysed but kept silent. Use when the user asks for their YouTrack notifications, inbox, queue, recent activity, "what happened on my tickets", or "what did I get notified for". Optional argument - number of issues to scan (default 50).
---

# YouTrack Notification Inbox

Reconstruct the user's recent YouTrack notification feed and reduce it to the items that need the user's attention. The YouTrack MCP does not expose the actual notification feed, so approximate it: issues the user is involved in, sorted by most recent update, with the last activity attributed to whoever caused it.

**Output principle:** classify every issue, but show only the "needs your attention" items. FYI, resolved, verified, done and waiting-on-others issues are silent: no tables, no rows, no summary paragraph about them. Their only trace in the output is the header widget and a single count line.

**Every run starts with the same header widget:** one HTML page with two charts, (1) the aging timeline, (2) who owes whom. Every issue dot and box links to that issue in YouTrack and shows a hover tooltip. It is rendered by `render_widget.py` in this skill's directory, never hand-drawn, so it looks identical each run (see "Header widget"), and shown inline with `html_render`.

## Arguments

`$ARGUMENTS` may contain a number N — how many issues to scan. Default: 50.

## Steps

1. **Load tools.** If the YouTrack MCP tools are deferred, load them via ToolSearch:
   `select:mcp__youtrack__get_current_user,mcp__youtrack__search_issues,mcp__youtrack__get_issue_comments`
   For the header widget also load `select:mcp__t3-code__html_preview,mcp__t3-code__html_render` (T3 Code only; see step 8 for the fallback).

2. **Identify the user.** Call `get_current_user` to get their login (needed to tell their own actions apart from others').

3. **Find candidate issues.** Call `search_issues` with:
   ```
   for: me or reporter: me or mentions: me or commenter: me sort by: updated desc
   ```
   with `customFieldsToReturn: ["Type", "State", "Assignee", "Priority"]`.
   `search_issues` caps `limit` at 20 — page with `offset` 0, 20, 40, … (in parallel) until you have N issues or `hasNextPage` is false.

4. **Fetch ALL comments for every issue — do not stop at the first page.**
   Resolved/Verified/Done issues still need reading: an explicit ask can sit on a Verified ticket (e.g. "please deploy at the next possibility").
   For each issue, call `get_issue_comments` with `limit: 10`, starting at `offset: 0`, and keep incrementing the offset by 10 until a call returns fewer than 10 comments. Missing later pages silently hides the most recent activity (this includes restricted-visibility comments, e.g. Sensory-Minds-only — they are returned normally since the MCP runs as the user, they just carry no visibility marker).
   Comment `createdAt`/`updatedAt` are epoch **milliseconds** — convert to human-readable dates in the user's time zone.
   **For more than ~15 issues, fan out:** split the issue list into batches of ~10 and spawn parallel subagents (general-purpose), each instructed (read-only) to load the tool via ToolSearch, paginate all comments, and return a compact JSON array per issue with: last comment by someone other than the user (author, date, short gist), last comment overall, `class` (fyi / waiting_on_others / waits_on_me), `waitsOnMe` (false, or the specific ask, who asked, when), `who` (YouTrack login of the counterpart: who is waiting on the user, or whom the user is waiting on; null for fyi), `since` (YYYY-MM-DD the ball landed on the current side: the ask's date for waits_on_me, the user's last action for waiting_on_others), `ask` (a few words: the ask for waits_on_me, what the user is waiting for in waiting_on_others; null for fyi), and a one-line note. Pass each batch the issue states/assignees/priorities/updatedAt so agents can classify without extra calls. This keeps the raw comment threads out of the main context.
   **Re-run in the same session:** compare each issue's `updatedAt` with the previous run. Only re-fetch comments for issues that changed or are new (start at the last known page); reuse the earlier classification for the rest.

5. **Determine the latest activity.** For each issue, look at the most recent activity **by someone other than the user**, and at whether the user acted after it. `updatedAt` newer than the newest comment means a field-only change — never invent a comment to explain it.

6. **Classify each issue** (internally — only class C is shown):
   - **A. FYI** — resolved/verified/done, or activity that needs nothing from the user.
   - **B. Waiting on others** — the user acted last; someone else must respond, review, test, approve or decide.
   - **C. Needs your attention** — any of:
     - an explicit request, unanswered direct question or @mention addressed to the user with no later reply/action from the user;
     - an unresolved issue assigned to the user where someone is waiting on them (feedback to implement, a bug reported back, a retest failure);
     - an Open issue assigned to the user that nobody has touched for a while (soft item).
   Check chronology: a request answered by a LATER comment from the user is not class C. If the ask may have been handled outside YouTrack (deploy, daily, chat), still list it but add a short caveat.

7. **Render the header widget.** Write a JSON file (schema in the docstring of `render_widget.py`):
   - `today` (local date), `scanned` (M), `fyi` (count of class A);
   - `items`: one entry per class B and class C issue with `id`, `group`, `who`, `since`, `summary`, `ask`.
     - `group`: class C → `"me"`; class B with State `Testing` → `"test"`; any other class B → `"wait"`.
     - `who`: the counterpart's YouTrack login. For C, use the person who asked, or the reporter for a soft "assigned and untouched" item. For B, use the person whose move it is; if it's the client, use the internal login relaying it (e.g. a.juettner).
     - `since`: the date the ball landed on the current side.
     - `summary`: the issue summary from `search_issues`. `ask`: a few words, shown in the hover tooltip.
     - Links default to `https://agile.sensory-minds.com/issue/<id>`; set `url` on an item only if it differs.
   Put the JSON and the output in this session's scratchpad directory when one is listed, otherwise in `${TMPDIR:-/tmp}/youtrack-inbox/`. Run:
   ```
   python3 ~/.claude/skills/youtrack-inbox/render_widget.py <data.json> <out_dir>
   ```
   It prints one absolute HTML path with a timestamp in the name, so a viewer never shows a cached old widget. Never edit the script or the HTML during a run.

8. **Report — widget, then only class C.**
   First show the widget: call `html_preview` with `path` = the HTML path, then `html_render` with the same `path`, `title: "YouTrack inbox"` and `height` = the preview's `contentHeight`. Don't mention or describe it in the reply.
   If the `html_*` tools are not available (not running in T3 Code), put the HTML path as the first line of the reply instead, as an absolute path.
   Then output exactly this, nothing else:

   ```
   **YouTrack — <K> need your attention** (scanned <M> issues)

   1. https://agile.sensory-minds.com/issue/bmwr-328 — General check for component spacing · In Progress · Minor
      u.kurakh (11-30): spacing between cross-link cards and News now too small — **"Could you check it?"**
   2. https://agile.sensory-minds.com/issue/bmwr-119 — CMS testing | internal feedback · Open · Minor
      a.juettner (11-27): **make the Stammseiten/Alle Seiten buttons independent of filters and search** — not acknowledged yet
   …

   _Silent: <x> FYI/resolved, <y> waiting on others._
   ```

   Formatting rules:
   - Each item is two lines: (1) the BARE URL, then summary · State · Priority; (2) who asked, when, and the concrete expected action.
   - The URL must be bare (e.g. `https://agile.sensory-minds.com/issue/bmwr-104`), NOT a markdown link — terminals auto-linkify plain URLs; markdown links are not clickable for this user.
   - Address the user as "you"; refer to others by their YouTrack login. **Bold** the explicit ask or the unanswered question. Quote or tightly paraphrase; one line, no history recap.
   - Order: hard asks first (explicit requests, unanswered direct questions, bugs reported back, feedback to implement), most urgent at the top (higher Priority first, then the longest-waiting ask); soft items (assigned and untouched) last.
   - Add a caveat in the same line only when it changes what the user should do (e.g. "may already be deployed — check").
   - If K is 0, print `**YouTrack — nothing needs your attention** (scanned <M> issues)` and the silent-count line.
   - On a re-run in the same session, append `(new)` to items that were not in the previous run's list, and add one line after the list naming items that dropped off since the last run (IDs only, e.g. `_Cleared since last run: bmwr-295, bmwr-330._`).
   - The widget comes first (step 8 above). No caption or commentary on it. If the script or the render fails, say so in one line with the error and continue with the list; never substitute a hand-made chart.
   - Do NOT print tables, FYI rows, waiting-on-others rows, a "bottom line" paragraph, or a recap of class A/B issues. If the user asks for them, provide them then.

## Header widget (fixed design — reference)

`render_widget.py` is the source of truth. This description is so the look is recognisable and nobody "improves" it per run.

- **Shared:** one self-contained HTML file, two inline SVGs (viewBox 680 wide, scale down fluidly) stacked with a 12px gap. No page background or outer card: text and lines use the host theme variables (`--foreground`, `--muted-foreground`, `--border`, `--font-sans`) with fallbacks, so it also opens standalone in a browser. Colors by role, with light/dark values switched via `prefers-color-scheme`:
  - waits on me: orange `#f47230` / `#e76624`
  - Testing: aqua `#00b894` / `#00a888`
  - waiting on someone: blue `#257de0` / `#338ced`
  - FYI: gray `#d9d9d9` / `#3a3a3a`
  - text uses text inks only.
- **Links:** every issue dot (chart 1), every issue box (chart 2) and the oldest-item label is an `<a target="_blank">` to the issue, with an enlarged invisible hit area, a foreground outline on hover/focus, and a tooltip `id — summary / who · since YYYY-MM-DD (N d) / ask`.
- **1. Aging timeline (680×194):**
  - Three lanes top to bottom (Waits on me, Testing, Waiting on someone). Each lane label is a colored dot, a bold count and the label.
  - One dot per issue on a month axis, placed by `since`. Today is the right edge; the axis spans back to the oldest item, at least 60 days. Dots that collide stack vertically.
  - The oldest item in each lane is labelled `id · N d`.
  - Footer: `<fyi> FYI / done · <M> scanned`.
- **2. Who owes whom (680×≥180):**
  - One row per counterpart login, sorted by people waiting on me first, then by total. More than 6 rows collapse into `+n others` (its boxes still link to their own issues).
  - A vertical axis splits each row: orange boxes to the left ("they wait on me") and aqua (Testing) then blue boxes to the right ("I wait on them"), oldest nearest the axis, each side with a count. One box = one issue.
  - Right panel: the three totals as colored square, big bold number and label. Below them: `<fyi> FYI / done`.

## Pitfalls

- Never summarize an issue from a partial comment list — always paginate to the end (step 4).
- Do not modify anything: no comments, no state changes, no work logs. This skill is read-only.
- `updatedAt` on the issue can be newer than the newest comment (field-only changes); don't invent a comment to explain it.
- A request answered by a LATER comment from the user is not "needs your attention" — check chronology.
- Silence means silence: the full analysis of class A/B issues happens, but it never reaches the output beyond the header widget and the count line.
- The widget needs `who`, `since` and `summary` for every class B/C issue. On a re-run, reuse them from the previous run for unchanged issues.
