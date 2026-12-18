-- AX indexes text in UTF-16 code units. Lua string positions are byte offsets.
local function units(s)
  local length = 0
  for _, code in utf8.codes(s) do length = length + (code > 0xffff and 2 or 1) end
  return length
end

-- Rex 1.0.1 captures the whole buffer. Locate the visible rows in its unwrapped
-- output, keeping hard newlines but skipping the row breaks added by AX.
local function viewport(buffer, rows)
  -- Anchor on the longest row. A prompt or a single space can occur thousands
  -- of times in a capture. Bound the work on Hammerspoon's main thread.
  local anchor = 1
  for i, row in ipairs(rows) do
    if #row.text > #rows[anchor].text then anchor = i end
  end
  local start = 1
  for _ = 1, 128 do
    local pos = buffer:find(rows[anchor].text, start, true)
    if not pos then return end
    start = pos + 1
    for i = anchor - 1, 1, -1 do
      if buffer:sub(pos - 1, pos - 1) == "\n" then pos = pos - 1 end
      pos = pos - #rows[i].text
      if pos < 1 then break end
    end
    if pos >= 1 then
      local cursor = pos
      for i, row in ipairs(rows) do
        if i > 1 and buffer:sub(cursor, cursor) == "\n" then cursor = cursor + 1 end
        if buffer:sub(cursor, cursor + #row.text - 1) ~= row.text then break end
        row.byte = cursor - pos + 1
        cursor = cursor + #row.text
        if i == #rows then return buffer:sub(pos, cursor - 1) end
      end
    end
  end
end

local function clean(url)
  url = url:gsub("[.,;:!?]+$", "")
  for _, pair in ipairs({ "()", "[]", "{}" }) do
    local left, right = pair:sub(1, 1), pair:sub(2)
    local _, opens = url:gsub("%" .. left, "")
    local _, closes = url:gsub("%" .. right, "")
    while closes > opens and url:sub(-1) == right do
      url, closes = url:sub(1, -2), closes - 1
    end
  end
  return url
end

local function matches(buffer, visible, location)
  local rows = {}
  for row in (visible .. "\n"):gmatch("([^\n]*)\n") do
    if row ~= "" or #rows > 0 then rows[#rows + 1] = { text = row, location = location } end
    location = location + units(row) + 1
  end
  while #rows > 0 and rows[#rows].text == "" do rows[#rows] = nil end
  if #rows == 0 then return {} end

  -- Most invocations are near the end. Avoid scanning megabytes of scrollback.
  local text = viewport(buffer:sub(-65536), rows)
  if not text and #buffer > 65536 then text = viewport(buffer, rows) end
  if not text then
    -- Output changed during capture, or the CLI is unavailable.
    local lines, byte = {}, 1
    for i, row in ipairs(rows) do
      lines[i], row.byte = row.text, byte
      byte = byte + #row.text + 1
    end
    text = table.concat(lines, "\n")
  end

  local links = {}
  for start, raw in text:gmatch([=[()([Hh][Tt][Tt][Pp][Ss]?://[^%s<>"'`]+)]=]) do
    local url = clean(raw)
    if url:match("://[^/?#]") then
      local parts = {}
      for _, row in ipairs(rows) do
        local a = math.max(0, start - row.byte)
        local b = math.min(#row.text, start + #url - row.byte)
        if a < b then
          parts[#parts + 1] = {
            location = row.location + units(row.text:sub(1, a)),
            length = units(row.text:sub(a + 1, b)),
          }
        end
      end
      links[#links + 1] = { url = url, parts = parts }
    end
  end
  return links
end

return matches
