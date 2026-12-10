#!/usr/bin/env python3
"""Walk straight on after a screen change and trace the field camera every vsync.

python3 tools/dev/playtest/camera_walk_up.py DISC.cue --exe EXE --out build/camwalk \
    --port 41190 --species 0 207 --case 100:0 --case 131:1 [--button UP] [--vsyncs 600]

Boots the card in original 2 MB RAM, optionally switches the partner (0 keeps the card's),
saves a field checkpoint, then for each SCREEN:EXIT warps from the checkpoint and holds the
button from the first vsync with control. Every vsync records the scroll (cameraX/Y), the
resident tile window, the held scroll (modCamDebtX/Y), the 3D drawing offset and the tamer's
world position. The tamer's height on screen is DRAWING_OFFSET_Y plus its projection, so the
debt is how far the tamer has drifted from its framed spot. A screenshot is taken at the
largest debt. CSV, JSON summary and screenshots go to --out.
"""
import argparse
import csv
import json
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from partner_walk import ROOT, WalkTest  # noqa: E402

FIELDS = ('n,screen,tstate,paused,gstate,pad,cx,cy,wx,wy,debtx,debty,shiftx,shifty,dox,doy,'
          'tx,tz,camcount,pref,hits,waits,misses,w,h,inflight,hold,cold,fq')


class CamTest(WalkTest):
    def trace(self, screen, ex, button, vsyncs, shot_at, early):
        e, a = self.e, self.e.A
        md = a('MAP_TILE_DATA')
        code = fr'''
if CW and CW.v then CW.v:remove() end
CW={{n=0,phase=0,done=false,lines={{}},maxd=0,shot=false,wait=0}}
local m=PCSX.getMemPtr()
local function u8(x) return tonumber(m[x%0x200000]) end
local function s8(x) local v=u8(x);if v>=128 then v=v-256 end;return v end
local function u16(x) return u8(x)+256*u8(x+1) end
local function s16(x) local v=u16(x);if v>=32768 then v=v-65536 end;return v end
local function u32(x) return u16(x)+65536*u16(x+2) end
local function s32(x) local v=u32(x);if v>=2147483648 then v=v-4294967296 end;return v end
local function fq()
 local h=u32({a('FILE_READ_QUEUE_HEAD')})
 if h<0x80000000 then return '-' end
 local t={{}}
 for i=0,11 do local c=u8(h+29+i);if c==0 then break end;if c>32 and c~=44 then t[#t+1]=string.char(c) end end
 return table.concat(t)..'/'..u8(h+28)
end
local pad=PCSX.SIO0.slots[1].pads[1]
local B=PCSX.CONSTS.PAD.BUTTON.{button}
CW.v=PCSX.Events.createEventListener('GPU::Vsync',function()
 if CW.done then return end
 if CW.phase==0 then
  m[{a('TAMER_SUB_STATE')}%0x200000]=0
  m[{a('TARGET_MAP')}%0x200000]={screen % 256};m[({a('TARGET_MAP')}+1)%0x200000]={screen // 256}
  m[{a('CURRENT_EXIT')}%0x200000]={ex}
  m[{a('TAMER_STATE')}%0x200000]=5
  CW.phase=1
  if {str(early).lower()} then pad.setOverride(B) end
  return
 end
 local scr=s16({a('CURRENT_SCREEN')});local ts=u8({a('TAMER_STATE')});local sp=u32({a('IS_SCRIPT_PAUSED')})
 if CW.phase==1 then
  CW.wait=CW.wait+1
  if CW.wait>3000 then CW.done=true;CW.err='no control';PCSX.pauseEmulator() end
  if scr=={screen} and ts==0 and sp==1 and u16({a('GAME_STATE')})==0 then CW.phase=2;pad.setOverride(B) else return end
 end
 CW.n=CW.n+1
 local tp=u32({a('TAMER_ENTITY')}+4)
 local st={a('MOD_TFS_STATS')}
 local dy=s16({a('modCamDebtY')});local dx=s16({a('modCamDebtX')})
 local row={{CW.n,scr,ts,sp,u16({a('GAME_STATE')}),u16({a('POLLED_INPUT')}),s16({md}+0x1bb4),s16({md}+0x1bb6),
  u8({a('MAP_TILE_X')}),u8({a('MAP_TILE_Y')}),dx,dy,s16({a('MOD_CAM_SHIFT')}),s16({a('MOD_CAM_SHIFT')}+2),
  s32({a('DRAWING_OFFSET_X')}),s32({a('DRAWING_OFFSET_Y')}),s32(tp+120),s32(tp+128),s32({a('TFS_CAMERA_COUNT')}),
  s32(st+4),s32(st+8),s32(st+12),s32(st+16),s8({md}+0x1bb8),s8({md}+0x1bb9),
  s32({a('TFS_INFLIGHT')}),s8({a('TFS_HOLD')}),u32({a('MOD_COLD_PENDING')}),fq()}}
 CW.lines[#CW.lines+1]=table.concat(row,',')
 local d=math.abs(dx)+math.abs(dy)
 if d>CW.maxd then CW.maxd=d;CW.maxn=CW.n end
 if (not CW.shot) and d>={shot_at} then CW.shot=CW.n;PCSX.pauseEmulator() end
 if CW.n>={vsyncs} or scr~={screen} or ts~=0 then
  pad.clearOverride(B);CW.done=true;PCSX.pauseEmulator()
 end
end)
PCSX.resumeEmulator();return 'armed'
'''
        self.lua(code)
        shot = None
        deadline = time.monotonic() + vsyncs / 10 + 400
        while self.lua('return CW.done') != 'true':
            if time.monotonic() > deadline:
                raise RuntimeError('wall timeout')
            if shot is None and self.lua('return CW.shot~=false') == 'true':
                shot = int(self.lua('return CW.shot'))
                e.run('shot', str(self.out / f'{self.tag}-{screen}-{ex}-debt.png'))
                e.run('resume')
            time.sleep(.2)
        e.run('shot', str(self.out / f'{self.tag}-{screen}-{ex}-end.png'))
        text = FIELDS + '\n' + self.lua("return table.concat(CW.lines,'\\n')") + '\n'
        path = self.out / f'{self.tag}-{screen}-{ex}.csv'
        path.write_text(text)
        err = self.lua('return CW.err or ""')
        return list(csv.DictReader(text.splitlines())), shot, err


def summarize(rows):
    if not rows:
        return {}
    debt = [abs(int(r['debtx'])) + abs(int(r['debty'])) for r in rows]
    doy = [int(r['doy']) for r in rows]
    held = sum(1 for d in debt if d)
    first = next((i for i, d in enumerate(debt) if d), None)
    longest = cur = 0
    for d in debt:
        cur = cur + 1 if d else 0
        longest = max(longest, cur)
    return dict(vsyncs=len(rows), max_debt=max(debt), max_debt_at=debt.index(max(debt)) + 1,
                held_vsyncs=held, first_held=None if first is None else first + 1, longest_held=longest,
                doy_min=min(doy), doy_max=max(doy), doy_start=doy[0],
                cy_start=int(rows[0]['cy']), cy_end=int(rows[-1]['cy']),
                tz_start=int(rows[0]['tz']), tz_end=int(rows[-1]['tz']),
                tx_start=int(rows[0]['tx']), tx_end=int(rows[-1]['tx']),
                waits=int(rows[-1]['waits']) - int(rows[0]['waits']),
                misses=int(rows[-1]['misses']) - int(rows[0]['misses']),
                held_with_queue=sum(1 for r, d in zip(rows, debt) if d and r['fq'] != '-'),
                held_reading=sum(1 for r, d in zip(rows, debt) if d and int(r['inflight']) >= 0),
                prefetches=int(rows[-1]['pref']) - int(rows[0]['pref']),
                map=f"{rows[0]['w']}x{rows[0]['h']}")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('disc')
    ap.add_argument('--exe', required=True)
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--port', type=int, default=41190)
    ap.add_argument('--card', default=str(ROOT / 'tools/dev/saves/corpus/20261027-d2796814.mcd'))
    ap.add_argument('--species', type=int, nargs='+', default=[0])
    ap.add_argument('--case', action='append', required=True, help='SCREEN:EXIT')
    ap.add_argument('--button', default='UP')
    ap.add_argument('--vsyncs', type=int, default=600)
    ap.add_argument('--shot-at', type=int, default=80)
    ap.add_argument('--early', action='store_true', help='hold the button from the warp, through the transition')
    ap.add_argument('--repeat', type=int, default=1)
    ap.add_argument('--attach', action='store_true')
    args = ap.parse_args()
    test = CamTest(args)
    e = test.e
    results = []
    if not args.attach:
        e.start(args.card)
        assert e.continue_game() == 0 and e.in_control(), 'boot did not reach control'
    try:
        for species in args.species:
            e.run('pause')
            if species:
                test.switch(species)
            e.run('resume')
            time.sleep(3)
            e.run('pause')
            base = args.out.resolve() / f'base-{species}.state'
            e.run('save', str(base))
            got = e.peek('PARTNER_ENTITY', 'I')
            for case in args.case:
                screen, ex = map(int, case.split(':'))
                for rep in range(args.repeat):
                    test.tag = f's{got}-r{rep}'
                    e.run('load', str(base))
                    e.run('pause')
                    rows, shot, err = test.trace(screen, ex, args.button, args.vsyncs, args.shot_at, args.early)
                    s = summarize(rows)
                    s.update(species=got, screen=screen, exit=ex, rep=rep, shot=shot, err=err)
                    results.append(s)
                    print(json.dumps(s), flush=True)
    finally:
        (args.out / 'summary.json').write_text(json.dumps(results, indent=1) + '\n')
        if not args.attach:
            e.stop()


if __name__ == '__main__':
    main()
