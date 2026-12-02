#!/bin/bash
# player_online_smoke.sh PLAYER SERVER [WORK]: the built Horizon Play reaches the online server. The server runs with
# its stand-in referee; the player boots OpenBIOS with no disc, connects with --online, makes a room (--online-room
# new) and the room's creation must be in its log (saves/horizon-play.log). CI runs it on the Linux, Windows and macOS
# builds (player.yml, desktop.yml); it needs no disc and no window manager beyond what the runner has.
set -u
P=$1 S=$2 T=${3:-$(mktemp -d)} PORT=${PORT:-18435}
mkdir -p "$T/saves"
"$S" -addr 127.0.0.1:$PORT -allow-dev -test-referee-ticks 100 > "$T/server.log" 2>&1 & SV=$!
sleep 2
"$P" --no-disc --windowed --saves "$T/saves" --frames ${FRAMES:-600} --online ws://127.0.0.1:$PORT/ws --online-room new \
  > "$T/player.log" 2>&1
echo "player exit $?"
kill $SV 2>/dev/null; wait $SV 2>/dev/null
grep -h "online" "$T/saves/horizon-play.log" || true
grep -q "online: room [A-Z0-9]* created" "$T/saves/horizon-play.log" || { echo "no room made"; cat "$T/server.log"; exit 1; }
