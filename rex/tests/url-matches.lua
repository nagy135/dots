-- Run from the checkout with: hs "$PWD/rex/tests/url-matches.lua"
local matches = dofile(_cli.args[1]:match("^(.*/)") .. "../.config/rex/url-matches.lua")
local function check(buffer, visible, expected)
  local links = matches(buffer, visible, 100)
  assert(#links == #expected)
  for i, url in ipairs(expected) do assert(links[i].url == url, links[i].url) end
  return links
end

local first, second = "https://example.org/a_(b)", "http://localhost:3000/?a=1&b=2"
local visible = "\nπ 😀 (" .. first .. ").\n\n" .. second .. "\n"
local buffer = "https://above.example/\n" .. visible .. "https://below.example/\n"
local links = check(buffer, visible, { first, second })
assert(links[1].parts[1].location == 107)
assert(links[1].parts[1].length == #first)
check("", visible, { first, second })
check(buffer, "\n\n", {})
check(buffer, "no links", {})
check("", "file:///tmp/x javascript:foo mailto:you@example.org", {})
check("", first .. " " .. first, { first, first })

local wrapped = "prefix\nhttps://exam\nple.org/a_(b)\n\n" .. second
local joined = "prefix\n" .. first .. "\n\n" .. second
links = check(joined .. string.rep("x", 70000), wrapped, { first, second })
assert(#links[1].parts == 2)
assert(links[1].parts[1].location == 107)
assert(links[1].parts[2].location == 120)
assert(links[2].parts[1].location == 107 + #first + 3)
check(first .. "\n" .. second, first .. "\n" .. second, { first, second })
check(first, "https:\n//example.org/a_(b)", { first })
print("URL matching tests passed")
