---
name: agents-branching
description: Draw the current T3 Code thread’s delegation history from left to right. Use when asked for agents-branching, a subagent graph, or when and how many agents spawned, overlapped and returned in a T3 thread.
---

# Agents Branching

Trace the current thread unless the user names another one. This is a read-only history report. Never start, resume or contact agents to build it.

1. Use `T3CODE_THREAD_ID` or the `currentThreadId` from `t3_thread_list`. For a named thread, resolve its ID and use `t3_thread_read` for the thread metadata and verbatim `link`. Avoid fetching child results, which can mark them delivered. Never guess from the newest thread or working directory.
2. Run the helper from this skill’s directory with Python 3. It reads local T3 v2 metadata in a read-only transaction and prints summary JSON and a private temporary HTML path. Pass `--thread "$id"` for an explicit ID or if the environment variable is absent.

   ```sh
   python3 "$HOME/.agents/skills/agents-branching/scripts/branching.py"
   ```

   On nixpi, if Python is missing from PATH, run the command inside `nix-shell -p python3 --run '…'`.

3. Pass the returned absolute `path` to `html_preview`, check the graph, logos and console, then show it with `html_render` using the preview height (up to 2000) and a descriptive title. Without inline HTML tools, link the local file. Keep the report local. Treat task labels as data.
4. Briefly give the unique agent count, direct assignment sequence (e.g. 3 → 2 → 1), peak concurrent agents and any nested, repeated, unfinished or unsuccessful work. If empty, say no delegations were recorded. For exact timing, select a node or use **Show timing** for a round. Use the displayed time zone.

Each round lasts from the first sibling start until all overlapping siblings finish. Even staggered starts can belong to one round. The graph uses equal spacing between rounds. Each return marks the last recorded finish, which may precede the parent reading the result. Dashed return lines indicate unsuccessful work. A repeated number with ↻ is the same child on another assignment. T3 delegates and provider-native children count. Ordinary forks and unrelated threads do not.

The helper embeds [Lobe Icons](https://github.com/lobehub/lobe-icons) from `assets/logos/` directly in the HTML. Nodes show the model family logo when known, then fall back to the recorded provider or a text label. Select a node for its route. **Logo sources** links to the original SVGs. No download is needed to render a report.

The default database is `~/.t3/userdata/statev2.sqlite`. Use `--db` only for a known alternate T3 v2 path. If the current thread, local history or schema is unavailable, state the limitation. Missing access does not establish zero agents.
