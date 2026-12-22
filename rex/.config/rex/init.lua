-- Rex keybindings migrated from kitty 0.51.1.
-- Source: ~/Code/nix-hosts/darwin/home/kitty.nix (keybindings) on top of kitty's built-in
-- keymap. kitty_mod = ctrl+shift. kitty "window" = Rex pane.
-- Rex defaults kept on purpose: cmd+w (close pane), shift+cmd+d (split down),
-- cmd+n (new session).

-- kitty.nix: "kitty_mod+s" = "goto_session"
rex.bind("ctrl+shift+s", "session.switch")

-- Panes (kitty windows)
rex.bind("ctrl+shift+enter", "pane.split.auto")   -- new_window
rex.bind("ctrl+shift+w", "pane.close")            -- close_window
rex.bind("ctrl+shift+]", "pane.focus_next")       -- next_window
rex.bind("ctrl+shift+[", "pane.focus_previous")   -- previous_window

-- Windows (kitty OS windows)
rex.bind("ctrl+shift+n", "client.window.new")     -- new_os_window

-- Tabs
rex.bind("ctrl+shift+t", "client.tab.new")                                -- new_tab
rex.bind("ctrl+shift+q", "client.tab.close")                              -- close_tab
rex.bind("ctrl+shift+right", "client.tab.next")                           -- next_tab
rex.bind("ctrl+shift+left", "client.tab.previous")                        -- previous_tab
rex.bind("ctrl+shift+.", "client.tab.move", { direction = "forward" })    -- move_tab_forward
rex.bind("ctrl+shift+,", "client.tab.move", { direction = "backward" })   -- move_tab_backward
rex.bind("ctrl+alt+shift+t", "client.tab.rename")                         -- set_tab_title
rex.bind("shift+cmd+i", "client.tab.rename")                              -- set_tab_title

-- Font size
rex.bind("ctrl+shift+=", "client.font.increase")    -- change_font_size all +2.0 (equal and plus)
rex.bind("ctrl+shift+-", "client.font.decrease")    -- change_font_size all -2.0
rex.bind("shift+cmd+-", "client.font.decrease")     -- change_font_size all -2.0
rex.bind("ctrl+shift+backspace", "client.font.reset") -- change_font_size all 0

-- Prompts, search
rex.bind("ctrl+shift+z", "client.prompt.previous")  -- scroll_to_prompt -1
rex.bind("ctrl+shift+x", "client.prompt.next")      -- scroll_to_prompt 1
rex.bind("ctrl+shift+/", "client.find.open")        -- search_scrollback

-- Terminal reset
rex.bind("ctrl+shift+delete", "com.superlogical.terminal.reset") -- clear_terminal reset active
rex.bind("alt+cmd+r", "com.superlogical.terminal.reset")         -- clear_terminal reset active

-- App
rex.bind("cmd+k", "client.palette.toggle")
rex.bind("ctrl+shift+f3", "client.palette.toggle")  -- command_palette
rex.bind("ctrl+shift+f5", "client.config.reload")   -- load_config_file
rex.bind("ctrl+cmd+,", "client.config.reload")      -- load_config_file

-- ===================================================================
-- tmux / tuios prefix keymap, prefix ` (tmux.conf, home/tuios.nix).
-- Rex tab = tmux window = tuios workspace. Where tmux and tuios differ,
-- tuios (the newer config) wins.
-- ===================================================================

local HOME = os.getenv("HOME") or "/Users/Viktor"
local TERMINAL = "com.superlogical.terminal.shell"

-- Hammerspoon draws over the focused pane and consumes the hint keys.
rex.action{
  name = "url_hints",
  title = "Open Visible URL with Hints",
  run = function(ctx)
    if not ctx.block_id then return end
    local result, err = rex.exec({
      "/opt/homebrew/bin/hs", "-q", HOME .. "/.config/rex/url-hints.lua", ctx.block_id,
    }, { timeout = 3 })
    if not result or not result.ok then
      error("URL hints require Hammerspoon: " .. tostring(result and result.stderr or err))
    end
  end,
}
rex.bind("ctrl+shift+e", "url_hints")

local function active_window(session_id)
  local view = rex.call("session.view", { session_id = session_id })
  return view and view.active_window_id
end

-- Show where focus history went, so the app follows into other sessions too.
local function follow(r)
  if r and r.reversed then
    rex.client.queue("session.select", { session_id = r.session_id, window_id = r.window_id })
  end
end

-- tmux `last-window`: flip between this tab and the one focused before it.
rex.action{
  name = "tab_last",
  title = "Last Tab",
  run = function(ctx)
    if not ctx.session_id then return end
    follow(rex.call("focus_history.reverse", {
      session_id = ctx.session_id,
      not_window_id = active_window(ctx.session_id),
    }))
  end,
}

-- The focused pane's working directory: its foreground process's cwd, which
-- needs no shell integration (zsh here reports no pwd to Rex).
local function pane_cwd(block_id)
  if not block_id then return nil end
  local r = rex.block.call("com.superlogical.terminal", "process", { block_id = block_id })
  return type(r) == "table" and r.foreground and r.foreground.cwd or nil
end

-- tmux `select-window -t N`: tab N of the focused session, counting from 1.
-- (client.tab.goto counts tabs across every session.) Like the patched tuios,
-- a missing tab is created, along with any tabs before it, in the pane's directory.
rex.action{
  name = "session_tab_goto",
  title = "Go to Tab in Session",
  args = { index = "integer" },
  run = function(ctx, args)
    local sid = ctx.session_id
    if not sid or args.index < 1 then return end
    local view = rex.call("session.view", { session_id = sid })
    local windows = view and view.windows or {}
    local target = windows[args.index] and windows[args.index].window_id
    if target then
      rex.call("session.focus_window", { session_id = sid, window_id = target })
      rex.client.queue("session.select", { session_id = sid, window_id = target })
      return
    end
    -- Create the missing tabs, then select the last one. The app ignores a
    -- session.select for a tab it hasn't heard of yet, and the new-tab events
    -- travel separately from this action's reply, so give them a moment first.
    local options = { cwd = pane_cwd(ctx.block_id) }
    for i = #windows + 1, args.index do
      local created = assert(rex.call("session.new_window", {
        session_id = sid,
        focus = i == args.index,
        layout = rex.layout.block{ flavor = TERMINAL, options = options },
      }))
      target = created.window_id
    end
    rex.exec({ "/bin/sleep", "0.3" })
    rex.client.queue("session.select", { session_id = sid, window_id = target })
  end,
}

-- `sesh last`: flip to the session used before this one.
rex.action{
  name = "session_last",
  title = "Last Session",
  run = function(ctx)
    follow(rex.call("focus_history.reverse", { not_session_id = ctx.session_id }))
  end,
}

-- `sesh connect`: pick a running Rex session, a sesh config or a zoxide
-- directory in the palette; a new one is created like sesh would.
local SESH = HOME .. "/.config/rex/sesh-picker.sh"
local SESH_CACHE = HOME .. "/Library/Caches/rex/sesh-picker.jsonl"

local function sesh_command(...)
  -- Use the login PATH for zoxide, jq and python3. Pass arguments verbatim.
  return { "/bin/zsh", "-lc", 'exec "$0" "$@"', SESH, ... }
end

local function sesh(...)
  local r, err = rex.exec(sesh_command(...), { timeout = 10 })
  if not r or not r.ok then
    error("sesh-picker.sh failed: " .. tostring(r and r.stderr or err))
  end
  return r.stdout
end

local function sesh_candidates()
  local file = io.open(SESH_CACHE, "r")
  if file then
    -- The open file stays on this snapshot while the next one is built.
    rex.exec.start(sesh_command("refresh", SESH_CACHE), { timeout = 10, detach = true })
  else
    -- Populate a missing cache once so the first picker has all three sources.
    rex.exec(sesh_command("refresh", SESH_CACHE), { timeout = 10 })
    file = io.open(SESH_CACHE, "r")
    if not file then return "" end  -- Still offer live Rex sessions if setup failed.
  end
  local candidates = file:read("*a")
  file:close()
  return candidates
end

local SESH_KINDS = {
  rex = { icon = "terminal", detail = "running" },
  config = { icon = "gear", detail = "sesh" },
  zoxide = { icon = "folder", detail = "zoxide" },
}

local function sesh_items(current)
  local seen, rows, items = {}, {}, {}
  local function add(kind, name, dir, id)
    if seen[name] then return end
    seen[name] = true
    -- Hide the current session and any matching config or directory.
    if id and id == current then return end
    local key = kind .. ":" .. name
    rows[key] = { kind = kind, name = name, dir = dir, id = id }
    items[#items + 1] = {
      id = key,
      title = name,
      subtitle = dir and dir:gsub("^" .. HOME:gsub("%p", "%%%0"), "~") or nil,
      icon = SESH_KINDS[kind].icon,
      detail = SESH_KINDS[kind].detail,
    }
  end

  local live = assert(rex.call("session.list"))
  for _, session in ipairs(live.sessions) do
    add("rex", session.label, nil, session.session_id)
  end
  for line in sesh_candidates():gmatch("[^\n]+") do
    local row = rex.json.decode(line)
    if type(row) == "table" and (row.kind == "config" or row.kind == "zoxide")
      and type(row.name) == "string" and type(row.dir) == "string" then
      add(row.kind, row.name, row.dir)
    end
  end
  return rows, items
end

rex.action{
  name = "sesh_picker",
  title = "Sessions: Rex, sesh and zoxide",
  run = function(ctx)
    local rows, items = sesh_items(ctx.session_id)
    local choice = rex.ui.pick{ title = "Session", placeholder = "Rex sessions, sesh, zoxide", items = items }
    local row = choice and rows[choice]
    if not row then return end

    if row.kind == "rex" then
      rex.client.queue("session.select", { session_id = row.id })
      return
    end
    local spec = rex.json.decode(sesh("spec", row.kind, row.name, row.dir))
    local created = assert(rex.call("session.create", spec))
    rex.client.queue("session.select", {
      session_id = created.session_id,
      window_id = created.initial_windows[1].window_id,
    })
  end,
}

-- tmux C-k: man page in a split to the right.
rex.action{
  name = "man_split",
  title = "Open Manpage in Vertical Split",
  run = function(ctx)
    local page = rex.ui.input{ title = "Open manpage in vertical split:" }
    if not page or not ctx.session_id then return end
    local argv = { "man" }
    for word in page:gmatch("%S+") do argv[#argv + 1] = word end
    if #argv == 1 then return end
    rex.call("session.new_split", {
      session_id = ctx.session_id,
      anchor_id = ctx.block_id,
      direction = "horizontal",
      side = "after",
      focus = true,
      layout = rex.layout.block{ flavor = TERMINAL, options = { command = argv } },
    })
  end,
}

-- Rex has no jump labels. Let Flash search a snapshot in a temporary pane.
rex.action{
  name = "flash_scrollback",
  title = "Jump in Scrollback with Flash",
  run = function(ctx)
    if not ctx.session_id or not ctx.block_id then return end
    rex.client.queue("pane.copy_mode.exit")
    assert(rex.call("session.new_layer", {
      session_id = ctx.session_id,
      bounds = { 0, 0, 1, 1 },
      focus = true,
      layout = rex.layout.block{
        flavor = TERMINAL,
        label = "Flash",
        options = {
          command = { "nvim", "-u", "NONE", "-i", "NONE", "-n",
                      "-c", "luafile ~/.config/rex/flash.lua" },
          env = { REX_FLASH_SOURCE = ctx.block_id },
        },
      },
    }))
  end,
}

-- tmux `bind -r` / tuios prefix_repeat: after `H/J/K/L, the next H/J/K/L
-- resizes again without the prefix; any other key leaves and works normally.
rex.action{
  name = "resize_repeat",
  title = "Resize Pane by 5 (repeatable)",
  args = { direction = "string" },
  run = function(ctx, args)
    rex.client.queue("pane.resize", { amount = 5, direction = args.direction })
    rex.client.queue("client.mode.enter", { name = "resize", once = true })
  end,
}

-- Prefix key itself: double tap ` for a literal backtick.
rex.bind("`>`", "pane.send_key", { key = "`" })

-- Tabs (tmux windows / tuios workspaces)
rex.bind("`>c", "client.tab.new")
rex.bind("`>n", "client.tab.next")
rex.bind("`>shift+n", "client.tab.previous")
rex.bind("`>q", "tab_last")
rex.bind("`>x", "client.tab.close")          -- tuios close_workspace (tmux: kill-pane)
rex.bind("`>shift+7", "client.tab.close")    -- tmux &
for i = 1, 9 do
  rex.bind("`>" .. i, "session_tab_goto", { index = i })
end
rex.bind("`>g", "session_tab_goto", { index = 3 })  -- tuios: lazygit workspace
rex.bind("`>p", "session_tab_goto", { index = 7 })  -- tuios
rex.bind("shift+left", "client.tab.previous")  -- tmux bind -n S-Left
rex.bind("shift+right", "client.tab.next")     -- tmux bind -n S-Right

-- Sessions
rex.bind("`>f", "sesh_picker")
rex.bind("`>shift+q", "session_last")
rex.bind("`>shift+s", "session.switch")        -- tuios built-in session switcher
rex.bind("`>shift+d", "session.close")         -- tmux kill-session
rex.bind("`>shift+x", "session.close")         -- tmux/tuios kill session

-- Splits
rex.bind("`>s", "pane.split", { direction = "down" })
rex.bind("`>-", "pane.split", { direction = "down" })
rex.bind("`>v", "pane.split", { direction = "right" })
rex.bind("`>shift+\\", "pane.split", { direction = "right" })  -- |
rex.bind("`>\\", "pane.split", { direction = "right" })
rex.bind("`>ctrl+k", "man_split")
rex.bind("`>z", "pane.zoom")

-- Pane focus
rex.bind("`>h", "pane.focus", { direction = "left" })
rex.bind("`>j", "pane.focus", { direction = "down" })
rex.bind("`>k", "pane.focus", { direction = "up" })
rex.bind("`>l", "pane.focus", { direction = "right" })
rex.bind("`>left", "pane.focus", { direction = "left" })
rex.bind("`>down", "pane.focus", { direction = "down" })
rex.bind("`>up", "pane.focus", { direction = "up" })
rex.bind("`>right", "pane.focus", { direction = "right" })
rex.bind("`>tab", "pane.focus_next")
rex.bind("`>shift+tab", "pane.focus_previous")
rex.bind("alt+h", "pane.focus", { direction = "left" })   -- tmux bind -n M-h
rex.bind("alt+j", "pane.focus", { direction = "down" })
rex.bind("alt+k", "pane.focus", { direction = "up" })
rex.bind("alt+l", "pane.focus", { direction = "right" })

-- Pane resize
rex.bind("`>shift+h", "resize_repeat", { direction = "left" })
rex.bind("`>shift+j", "resize_repeat", { direction = "down" })
rex.bind("`>shift+k", "resize_repeat", { direction = "up" })
rex.bind("`>shift+l", "resize_repeat", { direction = "right" })
rex.bind("resize/shift+h", "resize_repeat", { direction = "left" })
rex.bind("resize/shift+j", "resize_repeat", { direction = "down" })
rex.bind("resize/shift+k", "resize_repeat", { direction = "up" })
rex.bind("resize/shift+l", "resize_repeat", { direction = "right" })
rex.bind("resize/escape", "client.mode.exit")
rex.bind("`>alt+h", "pane.resize", { direction = "left" })  -- tmux M-h
rex.bind("`>alt+l", "pane.resize", { direction = "right" }) -- tmux M-l

-- Panes: misc
rex.bind("`>[", "pane.copy_mode.enter")        -- Vim scrollback: v/V to select, y to copy
rex.bind("copy/s", "flash_scrollback")
rex.bind("`>b", "pane.move_to_new_tab")        -- tmux break-pane
rex.bind("alt+enter", "client.quick_terminal.toggle")  -- tmux M-Enter scratch popup

-- Config
rex.bind("`>r", "client.config.reload")
rex.bind("`>ctrl+c", "client.config.reload")

-- Terminal font, as in kitty/Ghostty. It's an app setting, so run this once from
-- the command palette (cmd+k, "Use Mononoki Nerd Font"). Rex has no
-- setting for the interface font; the UI always uses the system font.
rex.action{
  name = "use_mononoki",
  title = "Use Mononoki Nerd Font",
  run = function()
    rex.client.queue("client.setting.terminal.typography.font", { value = "Mononoki Nerd Font" })
  end,
}

-- Sidebar (cmd+/ still works too)
rex.bind("cmd+b", "client.sidebar.toggle")
