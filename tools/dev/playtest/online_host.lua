-- Online battles: a test host inside PCSX-Redux that plays the server's part through the game's mailbox
-- (tools/player/online_queue.h, at 0x80700000 in the extra RAM of an 8 MB machine). Loaded by online_battle.py with
-- OH_CFG set first. It writes the mailbox header (keep=true leaves a valid one, as after loading a saved state, alone).
-- On every vsync it sets the host-link flag, drains the game's out ring into OH.log (TOrder and
-- THash frames), sends TMatchStart once armed, then TTick frames from two pad schedules, a few ticks ahead of the
-- game (or in bursts, with jitter on). Frames are the server protocol's (server/online/proto): version 1, type,
-- request id u16, big-endian fields.
local mem = PCSX.getMemPtr()
local MB = 0x700000
local MAGIC = 0x4E4F5A48
local RING = 1024
local OUT, IN = MB + 28, MB + 28 + RING

local function r32(a) return mem[a] + mem[a + 1] * 256 + mem[a + 2] * 65536 + mem[a + 3] * 16777216 end
local function w32(a, v) for i = 0, 3 do mem[a + i] = bit.band(bit.rshift(v, 8 * i), 255) end end
local function be32(v) return { bit.band(bit.rshift(v, 24), 255), bit.band(bit.rshift(v, 16), 255),
  bit.band(bit.rshift(v, 8), 255), bit.band(v, 255) } end

local function push(frame)
  local h, t = r32(MB + 20), r32(MB + 24)
  if h >= RING or t >= RING then return false end
  if (h - t) % RING + 2 + #frame > RING - 1 then return false end
  mem[IN + h] = #frame; h = (h + 1) % RING
  mem[IN + h] = 0; h = (h + 1) % RING
  for i = 1, #frame do mem[IN + h] = frame[i]; h = (h + 1) % RING end
  w32(MB + 20, h)
  return true
end

local function pop()
  local h, t = r32(MB + 12), r32(MB + 16)
  if h == t then return nil end
  if h >= RING or t >= RING then w32(MB + 16, h % RING); return false end
  local len = mem[OUT + t] + mem[OUT + (t + 1) % RING] * 256
  if len == 0 or len > 255 or len + 2 > (h - t) % RING then w32(MB + 16, h); return false end
  t = (t + 2) % RING
  local f = {}
  for i = 1, len do f[i] = mem[OUT + t]; t = (t + 1) % RING end
  w32(MB + 16, t)
  return f
end

local function u32(f, i) return ((f[i] * 256 + f[i + 1]) * 256 + f[i + 2]) * 256 + f[i + 3] end

-- the default schedules (the pad words of PadRead: TRIANGLE 0x10, CIRCLE 0x20, CROSS 0x40, SQUARE 0x80,
-- RIGHT 0x2000, LEFT 0x8000). Fighter 0 is the local tamer: it moves the command cursor, confirms (CIRCLE: the test
-- card has Circle confirm) and asks for the finisher.
-- Fighter 1 is the remote Digimon: one of its three techniques for 10 ticks out of 40, the finisher now and then.
local function padsFor(tick)
  local a, b = 0, 0
  if tick % 20 < 2 then a = a + 0x80 end
  if tick % 90 == 30 then a = a + 0x2000 elseif tick % 90 == 45 then a = a + 0x20 elseif tick % 90 == 60 then a = a + 0x8000 end
  local k = math.floor(tick / 40) % 3
  if tick % 40 < 10 then b = b + ({ 0x10, 0x20, 0x40 })[k + 1] end
  if tick % 25 < 2 then b = b + 0x80 end
  if OH.idleRemote then b = 0 end -- the remote fighter never acts: proves fighter 1 obeys the pad, not the AI
  return a, b
end

OH = OH_CFG
OH.log, OH.n, OH.next, OH.lastHash, OH.armed, OH.started, OH.ended, OH.wasOnline = {}, 0, 1, 0, false, false, false, false
OH.hashes, OH.orders = 0, 0
-- the header is the host's: written once (zero heads and tails, then the magic), as Horizon Play does with 8 MB
if OH.keep ~= true or r32(MB) ~= MAGIC then
  for a = 4, 24, 4 do w32(MB + a, 0) end
  w32(MB + 4, 1)
  w32(MB, MAGIC)
end
OH.listener = PCSX.Events.createEventListener('GPU::Vsync', function()
  OH.n = OH.n + 1
  if r32(MB) ~= MAGIC or r32(MB + 4) ~= 1 then return end
  if OH.link ~= false then w32(MB + 8, bit.bor(r32(MB + 8), 2)) else w32(MB + 8, bit.band(r32(MB + 8), bit.bnot(2))) end
  for _ = 1, 64 do
    local f = pop()
    if f == nil then break end
    if f == false then
      OH.log[#OH.log + 1] = 'v' .. OH.n .. ' damaged ring'
    elseif f[1] == 1 and f[2] == 7 and #f >= 12 then
      local t, h = u32(f, 5), u32(f, 9)
      OH.lastHash = t; OH.hashes = OH.hashes + 1
      if t == 0 then OH.sawZero = true end
      OH.log[#OH.log + 1] = string.format('hash %d %08x', t, h)
    elseif f[1] == 1 and f[2] == 6 and #f >= 8 then
      OH.orders = OH.orders + 1
      OH.log[#OH.log + 1] = string.format('order v%d %08x', OH.n, u32(f, 5))
    else
      OH.log[#OH.log + 1] = 'frame type ' .. tostring(f[2]) .. ' len ' .. #f
    end
  end
  local online = bit.band(r32(MB + 8), 1) ~= 0
  if online then OH.wasOnline = true elseif OH.wasOnline and not OH.ended then
    OH.ended = true
    OH.log[#OH.log + 1] = 'ended v' .. OH.n .. ' last tick sent ' .. (OH.next - 1)
  end
  if OH.armed and not OH.started then
    local s = be32(OH.seed)
    if push({ 1, 70, 0, 0, OH.me, 2, 20, s[1], s[2], s[3], s[4] }) then OH.started = true end
  end
  if online and OH.resultAt and OH.lastHash >= OH.resultAt and not OH.resultSent then
    -- the match is over for the server: the game hands the fight back to the AI and the real pad
    if push({ 1, 73, 0, 0 }) then OH.resultSent = true; OH.log[#OH.log + 1] = 'result sent after hash ' .. OH.lastHash end
  end
  if not online or OH.ended or OH.hold or OH.link == false then return end -- no link, no ticks
  if OH.next == 1 and OH.lastHash == 0 and not OH.sawZero then return end -- tick 1 only after the game's tick 0 hash
  if OH.jitter and (OH.n % 13) >= 3 then return end -- bursts: three vsyncs of ticks out of thirteen
  local ahead = OH.jitter and 12 or 4
  while OH.next <= OH.lastHash + ahead and OH.next <= OH.maxTicks do
    local a, b = padsFor(OH.next)
    local t, pa, pb = be32(OH.next), be32(a), be32(b)
    if not push({ 1, 71, 0, 0, t[1], t[2], t[3], t[4], 2, pa[1], pa[2], pa[3], pa[4], pb[1], pb[2], pb[3], pb[4] }) then break end
    OH.next = OH.next + 1
  end
end)
return 'online host ready'
