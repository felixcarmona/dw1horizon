#!/bin/bash
# player_online_smoke.sh PLAYER SERVER [WORK]: the built Horizon Play reaches the online server. The server runs with
# its stand-in referee; the player boots OpenBIOS with no disc, connects with --online, makes a room (--online-room
# new) and the room's creation must be in its log (saves/horizon-play.log). CI runs it on the Linux and macOS
# builds (player.yml, desktop.yml; the hosted Windows runner has no OpenGL 3.3); it needs no disc and no window manager beyond what the runner has.
set -u
P=$1 S=$2 T=${3:-$(mktemp -d)} PORT=${PORT:-18435}
mkdir -p "$T/saves"
"$S" -addr 127.0.0.1:$PORT -allow-dev -test-referee-ticks 100 > "$T/server.log" 2>&1 & SV=$!
sleep 2
"$P" --no-disc --windowed --saves "$T/saves" --frames ${FRAMES:-600} --online ws://127.0.0.1:$PORT/ws --online-room new \
  > "$T/player.log" 2>&1 & PL=$!
# bounded: a player that never exits (an error box no one closes, frames that never run) fails here with its logs
# instead of holding the job until the runner's limit
ok=""
for _ in $(seq 1 ${WAIT:-240}); do
  grep -qs "online: room [A-Z0-9]* created" "$T/saves/horizon-play.log" && { ok=1; break; }
  kill -0 $PL 2>/dev/null || break
  sleep 0.5
done
if kill -0 $PL 2>/dev/null; then
  echo "player still running: stopped"; kill $PL 2>/dev/null
  command -v taskkill > /dev/null && taskkill //F //IM "$(basename "$P")" > /dev/null 2>&1   # Windows: the program itself
fi
wait $PL 2>/dev/null; echo "player exit $?"
kill $SV 2>/dev/null; wait $SV 2>/dev/null
grep -h "online" "$T/saves/horizon-play.log" || true
[ -n "$ok" ] || grep -q "online: room [A-Z0-9]* created" "$T/saves/horizon-play.log" 2>/dev/null || {
  echo "no room made"; echo "--- player"; cat "$T/player.log"; echo "--- player log"; cat "$T/saves/horizon-play.log" 2>/dev/null
  echo "--- server"; cat "$T/server.log"; exit 1; }
