#!/bin/bash
# live_pair.sh OUT [PORT]: a live online fight between two Horizon Play players on this PC, through the real server with
# its referee, driven only through the game's own room menu (docs/handoff/online-battles-plan.md 2.9). Both players are
# put in the Arena lobby (screen 208) and walk into Hagurumon; A makes a room, B joins it with the code A's player
# logged, typed on the pad in the code box; A starts; both are sent to the Native Forest, walk into its wild
# ModokiBetamon and press techniques through Horizon Play's pad path until the fight ends; then both talk to Hagurumon
# again to hear the result. Each player's screen is kept at a few frames (OUT/a, OUT/b).
#
#   HP=horizon-play DISC=build/everything.cue SERVER=online-server REF=PKG CARD=continue.mcd STATE=forest.state \
#     tools/online/live_pair.sh OUT
#
# REF is a referee folder (b2p.wasm and the arena's kit, tools/online/make_kits.py); CARD a memory card with a save in
# the field; STATE a Horizon Play resume state of that save, made from the same DISC (a state of another disc does not
# resume), with Agumon or Gabumon as the partner. The server's log ends with the match: ticks, winner, reason, desyncs
# (0: the referee agreed with both games on every tick).
# WIDE_B=1 runs player B in Horizon Play's wide picture (width 424, the screen numbers of the wide view); its resume
# state must then be made with the wide picture on (STATE_B; wide states load only with it on), A stays 4:3.
# The frame numbers below were measured on the everything disc of 2026-12-02 (CIRCLE confirms there: libretro 8).
set -u
OUT=$1 PORT=${2:-18750}
: "${HP:?} ${DISC:?} ${SERVER:?} ${REF:?} ${CARD:?} ${STATE:?}"
rm -rf "$OUT"; mkdir -p "$OUT/sa" "$OUT/sb" "$OUT/a" "$OUT/b"
for c in sa sb; do cp "$CARD" "$OUT/$c/duckstation_shared_card_1.mcd"; done
cp "$STATE" "$OUT/sa/resume.state"; cp "${STATE_B:-$STATE}" "$OUT/sb/resume.state"
B_WIDE=(); [ -n "${WIDE_B:-}" ] && B_WIDE=(--set swanstation_GPU_HorizonWide=true --set swanstation_GPU_HorizonWideWidth=424)
D1=${D1:-:161} D2=${D2:-:162}
(Xvfb $D1 -screen 0 1600x1000x24 >/dev/null 2>&1 &); (Xvfb $D2 -screen 0 1600x1000x24 >/dev/null 2>&1 &)
"$SERVER" -addr 127.0.0.1:$PORT -referee-dir "$REF" -tps ${TPS:-10} -time-limit ${LIMIT:-40s} -allow-dev > "$OUT/server.log" 2>&1 & SV=$!
sleep 1
export SDL_AUDIODRIVER=dummy
# libretro ids: CROSS 0, SQUARE 1, UP 4, DOWN 5, LEFT 6, RIGHT 7, CIRCLE 8, TRIANGLE 9
# Into the Arena lobby (screen 208, entry 0; the mod executable's TAMER_SUB_STATE, TARGET_MAP, CURRENT_EXIT, TAMER_STATE)
# at frame B+30, and walk into Hagurumon there (it talks on touch: its first line shows about B+620).
lobby() { local b=$1; echo "$((b + 30)):poke:8012d471=00,$((b + 30)):poke:8012d612=00D0,$((b + 30)):poke:8012d647=00,$((b + 30)):poke:8012d472=05"; }
talk() { local b=$1; echo "$((b + 540)):7:7,$((b + 570)):4:80"; }
WARP=$(lobby 0)
TALK="$(talk 0),700:8:4"
# The result: at frame R (after the fight's end: LIMIT ends it if no KO does) each player waits for the result, goes back
# to the lobby and talks to Hagurumon, who tells it (won, lost, a draw) and marks it seen.
R=${R:-36000}
FRAMES=${FRAMES:-$((R + 1400))}
RES_Q() { echo "$R:until:results=1,$(lobby $R)$(shots $1 $((R + 650)) $((R + 700)) $((R + 1000)))"; }
RES_P="$((R - 240)):0:4,$((R - 160)):0:4,$((R - 80)):0:4,$(talk $R),$((R + 800)):8:4"   # (CROSS closes a menu a late technique press opened)
# The fight: walk into the wild Digimon from the forest's entry 1, then techniques (TRIANGLE, CIRCLE, CROSS in turn,
# SQUARE the finisher now and then). F is the frame the player arrives in the forest at.
fight() { # F STEP PATTERN
  local f=$1 s=$2 p=$3 out="" k b
  out="$((f + 60)):${FWALK1:-7}:${FWALK1N:-110},$((f + 60)):${FWALK2:-5}:${FWALK2N:-20}"
  for k in $(seq 1 6); do out="$out,$((f + 130 + 40 * k)):8:6"; done
  if [ -n "${ATTACK-1}" ]; then
    for g in $(seq $((f + 500)) $s $((R - 400))); do
      k=$(( (g / s) % $(echo $p | wc -w) )); b=$(echo $p | cut -d' ' -f$((k + 1))); out="$out,$g:$b:6"
    done
  fi
  echo "$out"
}
shots() { # X FRAME...
  local x=$1 out=""; shift
  for f in "$@"; do out="$out,$f:shot:$x/f$(printf %05d $f).ppm"; done; echo "$out"
}
# A: make a room (the first option), wait for B, start (the first option), close the match lines.
A_FW=${A_FW:-1850}
A_Q="$WARP$(shots $OUT/a 760 1000 1120 1260 ${A_SHOTS:-} $((A_FW + 300)) $((A_FW + 900)) $((A_FW + 2000)) $((A_FW + 4000))),1050:until:members=2,$(RES_Q $OUT/a)"
A_P="$TALK,800:8:4,1150:8:4,1300:8:4,1400:8:4,1500:8:4,1600:8:4,$(fight $A_FW 24 '9 8 0 9 8 0 1'),$RES_P"
DISPLAY=$D1 "$HP" --saves "$OUT/sa" --window 640x480 --frames $FRAMES --online ws://127.0.0.1:$PORT/ws \
  --qs-script "$A_Q" --press "$A_P" "$DISC" > "$OUT/a.log" 2>&1 & PA=$!
CODE=""
for _ in $(seq 1 600); do CODE=$(sed -n 's/.*online: room \([A-Z0-9]*\) created.*/\1/p' "$OUT/a.log" | head -1); [ -n "$CODE" ] && break; sleep 0.2; done
[ -n "$CODE" ] || { echo "A made no room"; kill $PA $SV; exit 1; }
echo "room $CODE" | tee "$OUT/code.txt"
# B: join (the second option), type the code on the keyboard grid (the alphabet in rows of eight, the delete cell after
# Z, OK under them): from the cell it is on, the shortest wrapped way to each letter's cell, CIRCLE on it; after the
# fifth letter the cursor is on OK and the next CIRCLE (E) sends the code.
ALPHA=ABCDEFGHJKMNPQRSTUVWXYZ23456789
f=960; KEYS=""; KB_SHOTS=""; r0=0; c0=0
for i in $(seq 0 $((${#CODE} - 1))); do
  c=${CODE:$i:1}; k=${ALPHA%%$c*}; k=${#k}; [ $k -ge 23 ] && k=$((k + 1))
  r=$((k / 8)) col=$((k % 8))
  d=$(( (r - r0 + 5) % 5 )); if [ $d -le 2 ]; then n=$d b=5; else n=$((5 - d)) b=4; fi
  for _ in $(seq 1 $n); do KEYS="$KEYS,$f:$b:4"; f=$((f + 16)); done
  d=$(( (col - c0 + 8) % 8 )); if [ $d -le 4 ]; then n=$d b=7; else n=$((8 - d)) b=6; fi
  for _ in $(seq 1 $n); do KEYS="$KEYS,$f:$b:4"; f=$((f + 16)); done
  KEYS="$KEYS,$f:8:4"; f=$((f + 20)); r0=$r c0=$col
  [ $i -eq 1 ] && KB_SHOTS="$((f + 4))"
done
E=$((f + 20))
B_FW=$((E + 500))
B_Q="$WARP$(shots $OUT/b 760 950 $KB_SHOTS ${B_SHOTS:-} $((E - 4)) $((E + 80)) $((E + 200)) $((B_FW + 300)) $((B_FW + 900)) $((B_FW + 2000)) $((B_FW + 4000))),$((E + 150)):until:phase=3,$(RES_Q $OUT/b)"
B_P="$TALK,770:5:4,800:8:4,900:8:4$KEYS,$E:8:4,$((E + 100)):8:4,$((E + 250)):8:4,$((E + 350)):8:4,$((E + 420)):8:4,$(fight $B_FW 36 '8 0 9'),$RES_P"
DISPLAY=$D2 "$HP" "${B_WIDE[@]}" --saves "$OUT/sb" --window ${B_WIN:-640x480} --frames $FRAMES --online ws://127.0.0.1:$PORT/ws \
  --qs-script "$B_Q" --press "$B_P" "$DISC" > "$OUT/b.log" 2>&1 & PB=$!
wait $PB; wait $PA
sleep 11   # the server logs the match 10 s after its end (hub.LateFrames)
kill $SV; wait 2>/dev/null
grep -h "online:" "$OUT/a.log" | sed 's/^/A /' | tail -4
grep -h "online:" "$OUT/b.log" | sed 's/^/B /' | tail -4
grep "match " "$OUT/server.log"
