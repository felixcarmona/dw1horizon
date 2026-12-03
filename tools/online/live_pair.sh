#!/bin/bash
# live_pair.sh OUT [PORT]: a live online fight between two Horizon Play players on this PC, through the real server with
# its referee, driven only through the game's own room menu (docs/handoff/online-battles-plan.md 2.9). Both players are
# put in the Arena lobby (screen 208) and walk into Hagurumon; A makes a room, B joins it with the code A's player
# logged, typed on the pad in the code box; A starts; both are sent to the room's map (MAP, below; the Native Forest by
# default), walk into its wild Digimon and press techniques through Horizon Play's pad path until the fight ends; then both talk to Hagurumon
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
# Per build (the full-language builds differ from the everything build the defaults were measured on):
#  - ELF_MAP: the build's SLUS_010.32.elf.map. The four pokes of the lobby warp (TAMER_SUB_STATE, TAMER_STATE, TARGET_MAP,
#    CURRENT_EXIT) are read from it; it defaults to build/<DISC's name>/exe-*/SLUS_010.32.elf.map, and if none is found the
#    addresses of the everything build (0x8012d8d1/2, 0x8012da72, 0x8012daa7) are used. A full-language build moves them
#    (about -0xF90): a wrong address warps nobody and the match ends with 0 ticks, reason 2.
#  - A_FW (default 2050; 2200 on the full-language builds): the frame A reaches the map at; B_SHIFT (0) moves B's later by
#    the same kind of amount; WALKOFF (60) and ATKOFF (500): frames after arrival when the walk and the techniques start
#    (push them later when the fight never begins). STATE must be made from the same DISC (see above).
# The frame numbers below were measured on the everything disc of 2026-12-02; the pokes below are the mod executable's addresses of 2026-12-03 (they move when main's data moves: read them from build/NAME/exe-en/SLUS_010.32.elf.map) (CIRCLE confirms there: libretro 8).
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
sym() { # NAME DEFAULT: the symbol's address (hex, no 0x) from ELF_MAP, else DEFAULT
  local m=${ELF_MAP:-} a=""
  [ -n "$m" ] || m=$(ls "${DISC%.cue}"/exe-*/SLUS_010.32.elf.map 2>/dev/null | head -1)
  [ -f "$m" ] && a=$(awk -v n="$1" '$2==n && $1 ~ /^0x8/ {print substr($1,3); exit}' "$m")
  echo "${a:-$2}"
}
S_SUB=$(sym TAMER_SUB_STATE 8012d8d1); S_MAP=$(sym TARGET_MAP 8012da72); S_EXIT=$(sym CURRENT_EXIT 8012daa7); S_TS=$(sym TAMER_STATE 8012d8d2)
echo "pokes: sub $S_SUB map $S_MAP exit $S_EXIT state $S_TS (A_FW ${A_FW:-2050})"
lobby() { local b=$1; echo "$((b + 30)):poke:$S_SUB=00,$((b + 30)):poke:$S_MAP=00D0,$((b + 30)):poke:$S_EXIT=00,$((b + 30)):poke:$S_TS=05"; }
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
# APPROACH="X Z ROT" (another map than the forest): at F+40 the tamer is put at X, Z facing ROT (game_state.py approach's
# pokes: the position data, the stored position, the entity's fixed-point place, the facing), in front of the wild
# Digimon; FWALK1/FWALK2 then walk the last steps.
approach() { # F
  [ -n "${APPROACH:-}" ] || return 0
  set -- $1 $APPROACH
  local w=$(( $2 & 0xffffffff )) z=$(( $3 & 0xffffffff )) W=$(( ($2 << 15) & 0xffffffff )) Z=$(( ($3 << 15) & 0xffffffff ))
  local f=$(( $1 + 40 ))
  printf ',%d:poke:801696d0=%08X,%d:poke:801696d8=%08X,%d:poke:80138da4=%08X,%d:poke:80138dac=%08X,%d:poke:801b5258=%08X,%d:poke:801b5260=%08X,%d:poke:801696ca=%04X' \
    $f $w $f $z $f $w $f $z $f $W $f $Z $f $(( $4 & 0xffff ))
}
fight() { # F STEP PATTERN
  local f=$1 s=$2 p=$3 out="" k b
  out="$((f + ${WALKOFF:-60})):${FWALK1:-7}:${FWALK1N:-110},$((f + ${WALKOFF:-60})):${FWALK2:-5}:${FWALK2N:-20}"
  for k in $(seq 1 6); do out="$out,$((f + 130 + 40 * k)):8:6"; done
  if [ -n "${ATTACK-1}" ]; then
    for g in $(seq $((f + ${ATKOFF:-500})) $s $((R - 400))); do
      k=$(( (g / s) % $(echo $p | wc -w) )); b=$(echo $p | cut -d' ' -f$((k + 1))); out="$out,$g:$b:6"
    done
  fi
  echo "$out"
}
shots() { # X FRAME...
  local x=$1 out=""; shift
  for f in "$@"; do out="$out,$f:shot:$x/f$(printf %05d $f).ppm"; done; echo "$out"
}
# A: make a room (the first option), close "Pick the map", move MAP rows down the map list (0 the Native Forest, the
# order of dget.c's OL_MAPS) and pick it, wait for B, start (the first option), close the match lines. The fight is on
# that map: FWALK1/FWALK2 must then be its walk from the arrival into the wild Digimon. A_PREV: a previews directory
# (build/NAME-previews) for A's map list.
MAP=${MAP:-0}
L=$((960 + 16 * MAP))
A_FW=${A_FW:-2050}
A_ARGS=(); [ -n "${A_PREV:-}" ] && A_ARGS=(--online-previews "$A_PREV")
A_MAPK=""; for k in $(seq 1 $MAP); do A_MAPK="$A_MAPK,$((944 + 16 * k)):5:4"; done
A_Q="$WARP$(approach $A_FW)$(shots $OUT/a 760 900 $((L + 10)) 1250 1320 1460 ${A_SHOTS:-} $((A_FW + 300)) $((A_FW + 900)) $((A_FW + 2000)) $((A_FW + 4000))),1250:until:members=2,$(RES_Q $OUT/a)"
A_P="$TALK,800:8:4,880:8:4$A_MAPK,$((L + 30)):8:4,1350:8:4,1500:8:4,1600:8:4,1700:8:4,1800:8:4,$(fight $A_FW 24 '9 8 0 9 8 0 1'),$RES_P"
DISPLAY=$D1 "$HP" "${A_ARGS[@]}" --saves "$OUT/sa" --window 640x480 --frames $FRAMES --online ws://127.0.0.1:$PORT/ws \
  --qs-script "$A_Q" --press "$A_P" "$DISC" > "$OUT/a.log" 2>&1 & PA=$!
CODE=""
for _ in $(seq 1 600); do CODE=$(sed -n 's/.*online: room \([A-Z0-9]*\) created.*/\1/p' "$OUT/a.log" | head -1); [ -n "$CODE" ] && break; sleep 0.2; done
[ -n "$CODE" ] || { echo "A made no room"; kill $PA $SV; exit 1; }
echo "room $CODE" | tee "$OUT/code.txt"
# B: join (the second option), type the code on the keyboard grid (every key in rows of ten: A-J, K-T, U-Z and the
# delete cell, 0-9; OK under them): from the cell it is on, the shortest wrapped way to each character's cell (rows
# first; the third row has 7 cells, and a column past them lands on its last one), CIRCLE on it; after the fifth
# character the cursor is on OK and the next CIRCLE (E) sends the code.
f=960; KEYS=""; KB_SHOTS=""; r0=0; c0=0
for i in $(seq 0 $((${#CODE} - 1))); do
  c=${CODE:$i:1}; case $c in [0-9]) k=$((30 + c));; *) k=$(( $(printf %d "'$c") - 65 ));; esac
  r=$((k / 10)) col=$((k % 10))
  d=$(( (r - r0 + 5) % 5 )); if [ $d -le 2 ]; then n=$d b=5 s=1; else n=$((5 - d)) b=4 s=4; fi
  for _ in $(seq 1 $n); do KEYS="$KEYS,$f:$b:4"; f=$((f + 16)); r0=$(( (r0 + s) % 5 )); [ $r0 -eq 2 ] && [ $c0 -gt 6 ] && c0=6; done
  w=10; [ $r -eq 2 ] && w=7
  d=$(( (col - c0 + w) % w )); if [ $d -le $((w / 2)) ]; then n=$d b=7; else n=$((w - d)) b=6; fi
  for _ in $(seq 1 $n); do KEYS="$KEYS,$f:$b:4"; f=$((f + 16)); done
  KEYS="$KEYS,$f:8:4"; f=$((f + 20)); r0=$r c0=$col
  [ $i -eq 1 ] && KB_SHOTS="$((f + 4))"
  [ $i -eq 3 ] && KB_SHOTS="$KB_SHOTS $((f + 4))"
done
E=$((f + 20))
B_FW=$((E + 500 + ${B_SHIFT:-0}))
B_Q="$WARP$(approach $B_FW)$(shots $OUT/b 760 950 $KB_SHOTS ${B_SHOTS:-} $((E - 4)) $((E + 80)) $((E + 200)) $((B_FW + 300)) $((B_FW + 900)) $((B_FW + 2000)) $((B_FW + 4000))),$((E + 150)):until:phase=3,$(RES_Q $OUT/b)"
B_P="$TALK,770:5:4,800:8:4,900:8:4$KEYS,$E:8:4,$((E + 100)):8:4,$((E + 250)):8:4,$((E + 350)):8:4,$((E + 420)):8:4,$(fight $B_FW 36 '8 0 9'),$RES_P"
DISPLAY=$D2 "$HP" "${B_WIDE[@]}" --saves "$OUT/sb" --window ${B_WIN:-640x480} --frames $FRAMES --online ws://127.0.0.1:$PORT/ws \
  --qs-script "$B_Q" --press "$B_P" "$DISC" > "$OUT/b.log" 2>&1 & PB=$!
wait $PB; wait $PA
sleep 11   # the server logs the match 10 s after its end (hub.LateFrames)
kill $SV; wait 2>/dev/null
grep -h "online:" "$OUT/a.log" | sed 's/^/A /' | tail -4
grep -h "online:" "$OUT/b.log" | sed 's/^/B /' | tail -4
grep "match " "$OUT/server.log"
