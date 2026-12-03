#!/bin/bash
# handheld_pad.sh SERIAL ACTION...: the pad of an Android handheld running Horizon Play, pressed over adb (sendevent on
# its controller's input device: the d-pad is hat 0, CIRCLE is BTN_SOUTH with the app's default buttons). Used for the
# live PC-vs-handheld fight through Hagurumon's room menu (docs/handoff/online-battles-plan.md 2.11).
#
#   ok | cross | up | down | left | right   one press
#   hold DIR SECONDS                         the d-pad held (walking)
#   code CODE                                types a room code on Hagurumon's keyboard grid (every key in rows of
#                                            ten: A-J, K-T, U-Z and the delete cell, 0-9; OK under them; the cursor
#                                            starts on A): the shortest wrapped way to each character, rows first
#                                            (the third row has 7 cells), CIRCLE on it, CIRCLE on OK at the end (the
#                                            cursor is there after the fifth character)
#   shot FILE                                the screen as PNG
#
#   tools/online/handheld_pad.sh ADB_SERIAL ok down ok ok code PF2KX
set -u
SERIAL=$1; shift
DEV=${DEV:-}
[ -n "$DEV" ] || DEV=$(adb -s "$SERIAL" shell getevent -p 2>/dev/null | tr -d '\r' |
  awk '/^add device/ {d=$4} /name:/ && /Controller/ {print d; exit}')
[ -n "$DEV" ] || { echo "no controller found on $SERIAL (set DEV)"; exit 1; }
# shell functions run on the handheld, so that one adb call presses a whole sequence in time
F="E=$DEV; syn() { sendevent \$E 0 0 0; };
btn() { sendevent \$E 1 \$1 1; syn; sleep 0.08; sendevent \$E 1 \$1 0; syn; sleep 0.25; };
hat() { sendevent \$E 3 \$1 \$2; syn; sleep \${3:-0.07}; sendevent \$E 3 \$1 0; syn; sleep 0.2; }"
S=""
while [ $# -gt 0 ]; do
  case $1 in
    ok) S="$S; btn 304" ;;
    cross) S="$S; btn 305" ;;
    up) S="$S; hat 17 -1" ;; down) S="$S; hat 17 1" ;; left) S="$S; hat 16 -1" ;; right) S="$S; hat 16 1" ;;
    hold) case $2 in up) a="17 -1" ;; down) a="17 1" ;; left) a="16 -1" ;; right) a="16 1" ;; esac
      S="$S; hat $a $3"; shift 2 ;;
    code) c=$2; shift; r0=0; c0=0
      for i in $(seq 0 $((${#c} - 1))); do
        l=${c:$i:1}
        case $l in [0-9]) k=$((30 + l));; [A-Z]) k=$(( $(printf %d "'$l") - 65 ));; *) echo "$l is not a key"; exit 1;; esac
        r=$((k / 10)) col=$((k % 10))
        d=$(( (r - r0 + 5) % 5 )); if [ $d -le 2 ]; then n=$d h="17 1" s=1; else n=$((5 - d)) h="17 -1" s=4; fi
        for _ in $(seq 1 $n); do S="$S; hat $h"; r0=$(( (r0 + s) % 5 )); [ $r0 -eq 2 ] && [ $c0 -gt 6 ] && c0=6; done
        w=10; [ $r -eq 2 ] && w=7
        d=$(( (col - c0 + w) % w )); if [ $d -le $((w / 2)) ]; then n=$d h="16 1"; else n=$((w - d)) h="16 -1"; fi
        for _ in $(seq 1 $n); do S="$S; hat $h"; done
        S="$S; btn 304"; r0=$r c0=$col
      done
      S="$S; btn 304" ;;
    shot) [ -n "$S" ] && adb -s "$SERIAL" shell "$F$S"; S=""
      adb -s "$SERIAL" exec-out screencap -p > "$2"; shift ;;
    *) echo "unknown action $1"; exit 1 ;;
  esac
  shift
done
[ -z "$S" ] || adb -s "$SERIAL" shell "$F$S"
