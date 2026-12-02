#!/bin/bash
# The room screens end to end (docs/player.md, "Online"): two Horizon Play windows and a real server. A makes a room
# for the forest from the menu, B types its code and joins, A starts the match, B surrenders; both see the result.
# Screenshots of each screen go to OUT. Needs Xvfb (a free display) and a disc built with the online module.
#   tools/player/test_online_rooms.sh HORIZON_PLAY DISC.cue ONLINE_SERVER [OUT] [PORT] [DISPLAY]
# (ONLINE_SERVER: `go build -o X ./cmd/online-server` in server/online; it runs with its stand-in referee here.)
set -u
HP=$1 DISC=$2 SERVER=$3
OUT=${4:-$(mktemp -d)} PORT=${5:-18650} DISP=${6:-:131}
mkdir -p "$OUT/sa" "$OUT/sb"; rm -f "$OUT"/*.ppm "$OUT/code.txt"
Xvfb "$DISP" -screen 0 1600x1000x24 >/dev/null 2>&1 & XV=$!
"$SERVER" -addr 127.0.0.1:$PORT -test-referee-ticks 200 > "$OUT/server.log" 2>&1 & SV=$!
sleep 1
export DISPLAY=$DISP SDL_AUDIODRIVER=dummy
# buttons: START 3, RIGHT 7, Triangle (back) 9
A="1500:menu:online,1520:shot:$OUT/a1-main-menu-online-card.ppm,1560:shot:$OUT/a2-online-screen.ppm"
A="$A,1600:shot:$OUT/a3-choose-arena.ppm,1640:until:code=1,1645:codeout:$OUT/code.txt,1660:shot:$OUT/a4-room-waiting.ppm"
A="$A,1680:until:members=2,1700:shot:$OUT/a5-room-full-start.ppm,1760:until:phase=3,1770:shot:$OUT/a6-match-on.ppm"
A="$A,1850:shot:$OUT/a7-game-with-room-line.ppm,1950:until:results=1,1960:shot:$OUT/a8-result-over-game.ppm"
A="$A,2100:menu:online,2120:shot:$OUT/a9-room-after-result.ppm"
"$HP" --saves "$OUT/sa" --window 1280x720 --frames 2160 --online ws://127.0.0.1:$PORT/ws --online-arena forest \
  --qs-script "$A" --press "1530:3:2,1570:3:2,1610:3:2,1720:3:2,1800:9:2,1830:9:2" "$DISC" > "$OUT/a.log" 2>&1 & PA=$!
for _ in $(seq 1 600); do [ -s "$OUT/code.txt" ] && break; sleep 0.2; done
B="1500:menu:online,1560:shot:$OUT/b1-online-screen.ppm,1600:type:@$OUT/code.txt,1610:shot:$OUT/b2-room-code-typed.ppm"
B="$B,1640:until:members=2,1660:shot:$OUT/b3-room-joined.ppm,1680:until:phase=3,1700:shot:$OUT/b4-match-on.ppm"
B="$B,1750:sleep:4000,1760:shot:$OUT/b5-surrender-focus.ppm,1800:until:results=1,1820:shot:$OUT/b6-room-result.ppm"
"$HP" --saves "$OUT/sb" --window 1280x720 --frames 1900 --online ws://127.0.0.1:$PORT/ws \
  --qs-script "$B" --press "1530:3:2,1545:7:2,1580:3:2,1620:3:2,1740:7:2,1780:3:2" "$DISC" > "$OUT/b.log" 2>&1 & PB=$!
wait $PB; wait $PA
kill $SV $XV 2>/dev/null; wait 2>/dev/null
ok=1
grep -q "online: result, winner 0, reason 1" "$OUT/a.log" || ok=0
grep -q "online: result, winner 0, reason 1" "$OUT/b.log" || ok=0
[ "$(ls "$OUT"/*.ppm 2>/dev/null | wc -l)" -ge 15 ] || ok=0
echo "room screens: $([ $ok = 1 ] && echo ok || echo FAILED) (code $(cat "$OUT/code.txt" 2>/dev/null), shots in $OUT)"
[ $ok = 1 ]
