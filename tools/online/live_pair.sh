#!/bin/bash
# live_pair.sh OUT [PORT]: a live online fight between two Horizon Play players on this PC, through the real server
# with its referee (docs/handoff/online-battles-plan.md 2.7, 2.8). Player A makes a room on the ONLINE screen, B types
# its code, both walk into the forest's wild ModokiBetamon from a resume state beside it, and both press techniques
# through Horizon Play's pad path until the fight ends. Each player's screen is kept at a few frames (OUT/a, OUT/b),
# its RAM at two frames of the fight (ram1450.bin, ram1650.bin: the tick images at 0x80710000).
#
#   HP=horizon-play DISC=build/everything.cue SERVER=online-server REF=PKG CARD=continue.mcd STATE=near.state \
#     tools/online/live_pair.sh OUT
#
# REF is a referee folder (b2p.wasm and the arena's kit, tools/online/make_kits.py); CARD a memory card whose save is
# on the forest screen (online_battle.py pair leaves one in each client folder); STATE a Horizon Play resume state of
# that save beside the wild Digimon (--suspend-at). The server's log ends with the match: ticks, winner, reason,
# desyncs (0: the referee agreed with both games on every tick) and both games' TEnd.
# ATTACK= (empty) leaves the fighters to their AI; LIMIT the match's time limit; TPS its ticks a second.
set -u
OUT=$1 PORT=${2:-18750}
: "${HP:?} ${DISC:?} ${SERVER:?} ${REF:?} ${CARD:?} ${STATE:?}"
rm -rf "$OUT"; mkdir -p "$OUT/sa" "$OUT/sb" "$OUT/a" "$OUT/b"
for c in sa sb; do cp "$CARD" "$OUT/$c/duckstation_shared_card_1.mcd"; cp "$STATE" "$OUT/$c/resume.state"; done
D1=${D1:-:161} D2=${D2:-:162}
(Xvfb $D1 -screen 0 1600x1000x24 >/dev/null 2>&1 &); (Xvfb $D2 -screen 0 1600x1000x24 >/dev/null 2>&1 &)
"$SERVER" -addr 127.0.0.1:$PORT -referee-dir "$REF" -tps ${TPS:-10} -time-limit ${LIMIT:-90s} -allow-dev > "$OUT/server.log" 2>&1 & SV=$!
sleep 1
export SDL_AUDIODRIVER=dummy
# the walk into the wild Digimon (libretro ids: UP 4, DOWN 5, LEFT 6, RIGHT 7, A/CIRCLE 8)
WALK=${WALK:-"1000:5:100,1000:7:100,1120:8:6,1170:8:6,1220:8:6,1270:8:6,1320:8:6"}
# techniques: TRIANGLE (9), CIRCLE (8), CROSS (0) in turn, SQUARE (1, the finisher) now and then
ATK_A=""; ATK_B=""
if [ -n "${ATTACK-1}" ]; then
  for f in $(seq 1700 24 26000); do k=$(( (f / 24) % 7 )); b=$(echo "9 8 0 9 8 0 1" | cut -d' ' -f$((k + 1))); ATK_A="$ATK_A,$f:$b:6"; done
  for f in $(seq 1712 36 26000); do k=$(( (f / 36) % 3 )); b=$(echo "8 0 9" | cut -d' ' -f$((k + 1))); ATK_B="$ATK_B,$f:$b:6"; done
fi
SH=",1150:shot:X/f01150.ppm,1450:dump:X/ram1450.bin,1600:shot:X/f01600.ppm,1650:dump:X/ram1650.bin"
SH="$SH,2000:shot:X/f02000.ppm,2600:shot:X/f02600.ppm,4400:shot:X/f04400.ppm,9000:shot:X/f09000.ppm"
A="10:menu:online,150:until:code=1,155:codeout:$OUT/code.txt,190:until:members=2,270:until:phase=3${SH//X/$OUT/a},29900:until:results=1,29950:shot:$OUT/a/end.ppm"
B="10:menu:online,120:type:@$OUT/code.txt,150:until:members=2,270:until:phase=3${SH//X/$OUT/b},29900:until:results=1,29950:shot:$OUT/b/end.ppm"
DISPLAY=$D1 "$HP" --saves "$OUT/sa" --window 640x480 --frames 30000 --online ws://127.0.0.1:$PORT/ws --online-arena ${ARENA:-forest} \
  --qs-script "$A" --press "40:3:2,80:3:2,120:3:2,230:3:2,300:9:2,340:6:2,370:6:2,400:3:2,460:3:2,$WALK$ATK_A" "$DISC" > "$OUT/a.log" 2>&1 & PA=$!
for _ in $(seq 1 600); do [ -s "$OUT/code.txt" ] && break; sleep 0.2; done
DISPLAY=$D2 "$HP" --saves "$OUT/sb" --window 640x480 --frames 30000 --online ws://127.0.0.1:$PORT/ws \
  --qs-script "$B" --press "40:3:2,55:7:2,90:3:2,135:3:2,300:9:2,340:6:2,370:6:2,400:3:2,460:3:2,$WALK$ATK_B" "$DISC" > "$OUT/b.log" 2>&1 & PB=$!
wait $PB; wait $PA
kill $SV; wait 2>/dev/null
grep -h "online:" "$OUT/a.log" | sed 's/^/A /' | tail -3
grep -h "online:" "$OUT/b.log" | sed 's/^/B /' | tail -3
grep "match " "$OUT/server.log"
