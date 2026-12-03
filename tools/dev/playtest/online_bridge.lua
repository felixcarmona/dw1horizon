-- Online battles: Horizon Play's link stood in for inside PCSX-Redux. The game's mailbox (include/dw/online.h, at
-- 0x80700000 in the extra RAM of an 8 MB machine) is joined to the real server by a relay process
-- (server/online/cmd/online-relay), which calls OB.x through the emulator's web API: it hands over the frames the
-- server sent (hex, comma-separated) and takes the frames the game sent. On every vsync this script sets the host-link
-- flag, drains the game's out ring and pushes what it can of the server's frames into the in ring.
local mem = PCSX.getMemPtr()
local MB = 0x700000
local MAGIC = 0x4E4F5A48
local RING = 1024
local OUT, IN = MB + 28, MB + 28 + RING

local function r32(a) return mem[a] + mem[a + 1] * 256 + mem[a + 2] * 65536 + mem[a + 3] * 16777216 end
local function w32(a, v) for i = 0, 3 do mem[a + i] = bit.band(bit.rshift(v, 8 * i), 255) end end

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
  for i = 1, len do f[i] = string.format('%02x', mem[OUT + t]); t = (t + 1) % RING end
  w32(MB + 16, t)
  return table.concat(f)
end

if OB ~= nil and OB.listener ~= nil then OB.listener:remove() end
OB = { inq = {}, out = {}, n = 0, damaged = 0, link = true }
if r32(MB) ~= MAGIC then -- the header is the host's: zero heads and tails, then the magic
  for a = 4, 24, 4 do w32(MB + a, 0) end
  w32(MB + 4, 1)
  w32(MB, MAGIC)
end

-- the relay's call: the server's frames in, the game's frames out
function OB.x(hexin)
  for f in string.gmatch(hexin or '', '[^,]+') do
    local t = {}
    for i = 1, #f, 2 do t[#t + 1] = tonumber(f:sub(i, i + 1), 16) end
    OB.inq[#OB.inq + 1] = t
  end
  local o = table.concat(OB.out, ',')
  OB.out = {}
  return o .. ';' .. bit.band(r32(MB + 8), 1)
end

OB.listener = PCSX.Events.createEventListener('GPU::Vsync', function()
  OB.n = OB.n + 1
  if r32(MB) ~= MAGIC or r32(MB + 4) ~= 1 then return end
  if OB.link then w32(MB + 8, bit.bor(r32(MB + 8), 2)) else w32(MB + 8, bit.band(r32(MB + 8), bit.bnot(2))) end
  for _ = 1, 64 do
    local f = pop()
    if f == nil then break end
    if f == false then OB.damaged = OB.damaged + 1 else OB.out[#OB.out + 1] = f end
  end
  while #OB.inq > 0 and push(OB.inq[1]) do table.remove(OB.inq, 1) end
end)
return 'online bridge ready'
