-- The probe of every run. It reads the start-up screen and the program's
-- variables from memory, and does the steps in SPOOGE_STEPS. It writes
-- events.txt, a line for each change, with tabs between the fields:
--   TIME screen TITLE STATUS NAME CREDITS CREDITS TITLE-ATTR STATUS-ATTR
--   TIME bar PIXELS COUNT ATTR       the progress bar, 0 to 192, and the text below it
--   TIME error N ATTR                the Nth error since the start waits for ENTER
--   TIME colours HEX HEX             12 entries of the tilemap palette, RRRGGGBB; NextReg 0x4A
--   TIME off PIXELS COUNT            the start-up ends, with this bar left in memory
--   TIME step STEP, TIME end         a step is complete; all of them are
-- The steps, with spaces between them:
--   error N      wait for error N
--   enter        press ENTER
--   bar N        wait until the bar of a download has N pixels
--   name TEXT    the first file has the name TEXT from now on
--   off          wait for the end of the start-up, and save Layer 2 (start)
--   done         let test/main.c run its operations, then save Layer 2 (end)
--                and RAM pages SPOOGE_PAGES (first-last) to pages.bin, and
--                main memory from 0x8000 to 0xBFFF to main.bin
-- The machine then stops, as at a power cut. Variables come from the link map
-- SPOOGE_MAP. SPOOGE_TITLE is the title in game.cfg.
local pinesy = ...
local machine = manager.machine
local PAGE_TEXT, COLS, BAR_COL, BAR_COLS = 11, 40, 8, 24
local ROW_TITLE, ROW_STATUS, ROW_NAME, ROW_BAR, ROW_COUNT, ROW_CREDITS = 11, 14, 16, 18, 20, 30
local TITLE = os.getenv("SPOOGE_TITLE")
local prog = machine.devices[":maincpu"].spaces["program"]
local regs = machine.devices[":regs_map"].spaces["program"]
local pens = machine.palettes[":palette"]
local out = io.open("events.txt", "w")

local addr = {}
for l in io.lines(os.getenv("SPOOGE_MAP")) do
  local n, a = l:match("^([%w_]+)%s*= %$(%x+) ; addr")
  if n then addr[n] = tonumber(a, 16) end
end

local function note(...)
  out:write(string.format("%.2f\t", machine.time:as_double()), table.concat({...}, "\t"), "\n")
  out:flush()
end

-- A row's characters and attributes; what is not a character is a full stop.
local function row(n)
  local s = pinesy.ram_read(0x40000 + PAGE_TEXT * 0x2000 + n * COLS * 2, COLS * 2)
  return s:gsub("(.).", "%1"), s:gsub(".(.)", "%1")
end
local function text(n)
  local chars, attrs = row(n)
  local first = chars:find("[^ ]")
  return chars:gsub("[^ -~]", "."):match("^%s*(.-)%s*$"), first and attrs:byte(first) or 0
end

-- The bar's pixels, or nil when the row is not a whole bar.
local function bar()
  local chars, attrs = row(ROW_BAR)
  local px, ended = 0, false
  for i = BAR_COL + 1, BAR_COL + BAR_COLS do
    local c = chars:byte(i)
    if c > 8 or (ended and c ~= 0) then return nil end
    px = px + c
    ended = c ~= 8
  end
  return px, attrs:byte(BAR_COL + 1)
end

-- Each error draws "ENTER" once. A new check can take less than a frame, so
-- the writes count, not what a frame shows.
local errors, seen_errors = 0, 0
spooge_tap = prog:install_write_tap(0x6000 + (ROW_COUNT * COLS + 14) * 2, 0x6000 + (ROW_COUNT * COLS + 14) * 2,
  "spooge_error", function(offset, data, mask)
    if data & 0xFF == 69 and regs:read_u8(0x53) == PAGE_TEXT then errors = errors + 1 end
  end)

local function pal(first, n)
  local s = ""
  for i = first, first + n - 1 do
    local c = pens:pen_color(i)
    s = s .. string.format("%02x", (c >> 21 & 7) << 5 | (c >> 13 & 7) << 2 | (c >> 6 & 3))
  end
  return s
end

local steps, at = {}, 1
for word in os.getenv("SPOOGE_STEPS"):gmatch("%S+") do steps[#steps + 1] = word end
local before, settled, last_bar = nil, nil, nil
local started, over, status, px, go = false, false, "", 0, false

-- With `whole`, the program has drawn all of its screen for sure.
local function look(whole)
  if regs:read_u8(0x6B) & 0x80 == 0 then
    if started and not over then
      over = true
      note("off", tostring(bar()), (text(ROW_COUNT)))
    end
    return
  end
  local title, ta = text(ROW_TITLE)
  if title ~= TITLE then return end
  local s, sa = text(ROW_STATUS)
  local now = table.concat({title, s, (text(ROW_NAME)), (text(ROW_CREDITS)), (text(ROW_CREDITS + 1)), ta, sa}, "\t")
  if (whole or now == before) and now ~= settled then
    if not started then
      started = true
      note("colours", pal(0x200, 12), string.format("%02x", regs:read_u8(0x4A)))
    end
    settled, last_bar, status = now, nil, s
    note("screen", now)
  end
  before = now
  if now ~= settled then return end
  if errors ~= seen_errors then
    local _, attrs = row(ROW_COUNT)
    seen_errors = errors
    note("error", errors, attrs:byte(15))
  end
  local p, a = bar()
  local count = text(ROW_COUNT)
  if p and count:match("^%d+K / %d+K$") then
    px = p
    if p .. count ~= last_bar then
      last_bar = p .. count
      note("bar", p, count, a)
    end
  end
end

-- "Connecting" can show for less than two frames. The program talks to the WiFi
-- module with the screen complete, so its first byte is the time to look.
spooge_uart = machine.devices[":maincpu"].spaces["io"]:install_write_tap(0x133B, 0x133B, "spooge_uart",
  function() if status ~= "Connecting" and status ~= "Downloading" and machine.time:as_double() >= 7 then look(true) end end)

-- Is the step complete? The second result is how many words it has.
local function step()
  local what, arg = steps[at], steps[at + 1]
  if what == "error" then return seen_errors >= tonumber(arg), 2
  elseif what == "enter" then
    pinesy.type("{ENTER}")
    return true, 1
  elseif what == "bar" then return status == "Downloading" and px >= tonumber(arg), 2
  elseif what == "name" then
    local p = prog:read_u8(addr._orig_files) + 256 * prog:read_u8(addr._orig_files + 1)
    for i = 1, #arg do prog:write_u8(p + i - 1, arg:byte(i)) end
    return true, 2
  elseif what == "off" then
    if over then pinesy.layer2("start") end
    return over, 1
  elseif what == "done" then
    if not go then
      prog:write_u8(addr._test_go, 1)
      go = true
    end
    if prog:read_u8(addr._test_done) ~= 1 then return false end
    pinesy.layer2("end")
    local first, last = os.getenv("SPOOGE_PAGES"):match("(%d+)-(%d+)")
    local f = assert(io.open("pages.bin", "wb"))
    f:write(pinesy.ram_read(0x40000 + first * 0x2000, (last - first + 1) * 0x2000))
    f:close()
    f = assert(io.open("main.bin", "wb"))
    for a = 0x8000, 0xBFFF do f:write(string.char(prog:read_u8(a))) end
    f:close()
    return true, 1
  end
  error("no step " .. what)
end

spooge_probe = emu.add_machine_frame_notifier(function()
  if not at or machine.time:as_double() < 7 then return end
  look()
  while steps[at] do
    local complete, words = step()
    if not complete then return end
    note("step", table.concat(steps, " ", at, at + words - 1))
    at = at + words
  end
  if pinesy.typing() then return end
  at = nil
  note("end")
  machine:exit()
end)
