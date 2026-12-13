-- Run in a clean Neovim with only the Nix-provided Flash plugin.
vim.cmd("packadd flash.nvim")
local flash = require("flash")
flash.setup({})
vim.api.nvim_set_hl(0, "FlashLabel", { fg = "#071820", bg = "#67e8f9", bold = true })

local lines = vim.fn.systemlist({
  vim.env.REX_BIN_DIR .. "/rex", "capture", "-b", vim.env.REX_FLASH_SOURCE, "--trim", "--unwrap",
})
if vim.v.shell_error ~= 0 then error(table.concat(lines, "\n")) end

vim.bo.buftype = "nofile"
vim.api.nvim_buf_set_lines(0, 0, -1, false, lines)
vim.bo.modifiable = false
vim.o.statusline = " Flash   s jump   v/V select   y copy   q quit%=%l/%L "
vim.cmd("normal! G")

local function jump() flash.jump() end
vim.keymap.set({ "n", "x", "o" }, "s", jump)
vim.keymap.set({ "n", "x" }, "q", "<Cmd>quit!<CR>")
vim.keymap.set("x", "<CR>", "y")
vim.api.nvim_create_autocmd("TextYankPost", {
  callback = function()
    local event = vim.v.event
    if event.operator ~= "y" then return end
    local text = table.concat(event.regcontents, "\n")
    if event.regtype == "V" then text = text .. "\n" end
    vim.fn.system({ "/usr/bin/pbcopy" }, text)
    if vim.v.shell_error ~= 0 then error("Could not copy to clipboard") end
    vim.schedule(function() vim.cmd("quit!") end)
  end,
})
vim.schedule(jump)
