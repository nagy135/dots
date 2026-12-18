-- Run by the Rex action via hs.ipc. Only the block ID crosses the command line.
local script, block = _cli.args[1], _cli.args[2]
local matches = dofile(script:match("^(.*/)") .. "url-matches.lua")
local rex = "/Applications/Rex.app/Contents/Helpers/Rex Server.rex/Contents/MacOS/rex"
local app = hs.application.frontmostApplication()
if not app or app:bundleID() ~= "com.superlogical.rex" then return end
local ax = hs.axuielement.applicationElement(app)
local pane = ax:attributeValue("AXFocusedUIElement")
if not pane or pane:attributeValue("AXRole") ~= "AXTextArea" then return end

if _G.rexUrlHints then _G.rexUrlHints.close() end
local state = {}
_G.rexUrlHints = state -- Keep the canvas and event tap alive after hs exits.
local function close()
  if _G.rexUrlHints ~= state then return end
  _G.rexUrlHints = nil
  if state.tap then state.tap:stop() end
  if state.watch then state.watch:stop() end
  if state.task and state.task:isRunning() then state.task:terminate() end
  if state.canvas then state.canvas:delete() end
end
state.close = close

local function focused()
  if not app:isFrontmost() or ax:attributeValue("AXFocusedUIElement") ~= pane then return false end
  if not state.frame then return true end
  local frame = pane:attributeValue("AXFrame")
  local range = pane:attributeValue("AXVisibleCharacterRange")
  return range and range.location == state.location and frame
    and frame.x == state.frame.x and frame.y == state.frame.y
    and frame.w == state.frame.w and frame.h == state.frame.h
end

local function draw(prefix)
  local canvas = state.canvas
  local elements = {
    { type = "rectangle", action = "fill", fillColor = { white = 0, alpha = 0.36 } },
  }
  for _, link in ipairs(state.links) do
    if link.key:sub(1, #prefix) == prefix then
      for _, rect in ipairs(link.rects) do
        elements[#elements + 1] = {
          type = "rectangle", action = "fill", frame = rect, compositeRule = "copy",
          fillColor = { hex = "#facc15", alpha = 0.28 },
        }
      end
      local first = link.rects[1]
      local label = link.key:sub(#prefix + 1)
      local width = first.h * #label
      local badge = { x = math.min(first.x, state.frame.w - width), y = first.y, h = first.h, w = width }
      elements[#elements + 1] = {
        type = "rectangle", action = "fill", frame = badge, roundedRectRadii = { xRadius = 3, yRadius = 3 },
        fillColor = { hex = "#67e8f9" },
      }
      elements[#elements + 1] = {
        type = "text", text = label, frame = badge, textAlignment = "center",
        textFont = "Menlo-Bold", textSize = first.h * 0.76, textColor = { hex = "#071820" },
      }
    end
  end
  canvas:replaceElements(elements):show()
end

local prefix = ""
local function keypress(key)
  if not state.links or key == "escape" then close() return end
  if key == "delete" and prefix ~= "" then
    prefix = prefix:sub(1, -2)
    draw(prefix)
    return
  end
  prefix = prefix .. key
  for _, link in ipairs(state.links) do
    if link.key == prefix then
      -- A live log may have moved under the overlay since it was drawn.
      local parts = {}
      for i, part in ipairs(link.parts) do
        parts[i] = pane:parameterizedAttributeValue("AXStringForRange", part) or ""
      end
      close()
      if table.concat(parts) ~= link.url then
        hs.alert.show("URL moved", 0.8)
      elseif not hs.urlevent.openURL(link.url) then
        hs.alert.show("Could not open URL", 0.8)
      end
      return
    elseif link.key:sub(1, #prefix) == prefix then
      draw(prefix)
      return
    end
  end
  close()
end

local function display(buffer)
  if _G.rexUrlHints ~= state or not focused() then close() return end
  if state.links then return end
  local range = pane:attributeValue("AXVisibleCharacterRange")
  local frame = pane:attributeValue("AXFrame")
  local visible = range and pane:parameterizedAttributeValue("AXStringForRange", range)
  if not visible or not frame then close() return end

  local links = matches(buffer, visible, range.location)
  if #links == 0 then close() hs.alert.show("No visible URLs", 0.8) return end
  local alphabet = "1234567890abcdefghijklmnopqrstuvwxyz"
  local digits = 1
  while (#alphabet) ^ digits < #links do digits = digits + 1 end
  for i, link in ipairs(links) do
    local n = #links - i
    link.key, link.rects = "", {}
    for _ = 1, digits do
      local index = n % #alphabet + 1
      link.key = alphabet:sub(index, index) .. link.key
      n = n // #alphabet
    end
    for _, part in ipairs(link.parts) do
      local rect = pane:parameterizedAttributeValue("AXBoundsForRange", part)
      if not rect or rect.h <= 0 or rect.w <= 0 then close() return end
      rect.x, rect.y = rect.x - frame.x, rect.y - frame.y
      link.rects[#link.rects + 1] = rect
    end
  end
  state.frame, state.location, state.links = frame, range.location, links
  state.canvas = hs.canvas.new(frame):level("overlay"):behavior({ "fullScreenAuxiliary", "moveToActiveSpace" })
  draw(prefix)
end

local types = hs.eventtap.event.types
state.tap = hs.eventtap.new({
  types.keyDown, types.leftMouseDown, types.rightMouseDown, types.scrollWheel,
}, function(event)
  if event:getType() ~= types.keyDown or not focused() then close() return false end
  local flags = event:getFlags()
  if flags.cmd or flags.ctrl or flags.alt then close() return false end
  keypress(hs.keycodes.map[event:getKeyCode()] or "")
  return true
end):start()
if not state.tap:isEnabled() then close() hs.alert.show("URL hints cannot read keys") return end
local function render(buffer)
  local ok, err = pcall(display, buffer)
  if not ok then close() error(err) end
end
local started = hs.timer.absoluteTime()
state.watch = hs.timer.doEvery(0.2, function()
  if not focused() then close() return end
  -- Don't hold up the keyboard for a very large scrollback capture.
  if not state.links and hs.timer.absoluteTime() - started > 500000000 then
    if state.task:isRunning() then state.task:terminate() end
    render("")
  end
end)
state.task = hs.task.new(rex, function(code, stdout)
  render(code == 0 and stdout or "")
end, { "capture", "-b", block, "--unwrap" })
if not state.task or not state.task:start() then render("") end
