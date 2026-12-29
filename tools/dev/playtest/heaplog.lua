-- opt-in malloc3 log (online_battle.py, ONLINE_HEAPLOG=1): the build's malloc3 and _freep addresses come in as HL_MALLOC3 and HL_FREEP
MLOG={}

function HEAPSTAT()
  local mem=PCSX.getMemPtr()
  local function rd(a) local o=a-0x80000000; if o<0 or o>0x1ffff8 then error('bad ptr') end; return mem[o]+mem[o+1]*256+mem[o+2]*65536+mem[o+3]*16777216 end
  local fp=rd(HL_FREEP); local p=fp; local tot,big,n,blocks=0,0,0,{}
  repeat
    local nxt=rd(p); local sz=rd(p+4)*8
    tot=tot+sz; if sz>big then big=sz end; n=n+1; blocks[#blocks+1]=string.format('%08x+%x',p,sz)
    p=nxt
  until p==fp or n>200
  return string.format('free=%d largest=%d blocks=%d [%s]',tot,big,n,table.concat(blocks,' '))
end
FORCE_NULL=tonumber(os.getenv('ONLINE_FORCE_NULL') or '') -- a malloc3 of exactly this many bytes fails (tests the load-failure path)
MB=PCSX.addBreakpoint(HL_MALLOC3,'Exec',4,'m3',function()
  local regs=PCSX.getRegisters(); local r=regs.GPR.n; local sz=r.a0; local ra=r.ra
  if FORCE_NULL and sz==FORCE_NULL then
    MLOG[#MLOG+1]=string.format('malloc3(%d)=forced NULL',sz); r.v0=0; regs.pc=ra; return
  end
  local st=''; if sz>=30000 then local ok,v=pcall(HEAPSTAT); st=ok and v or ('heapstat '..tostring(v)) end
  local bp; bp=PCSX.addBreakpoint(ra,'Exec',4,'m3r',function()
    MLOG[#MLOG+1]=string.format('malloc3(%d)=%08x %s',sz,PCSX.getRegisters().GPR.n.v0,st); bp:remove() end) end)
return 'ok'
