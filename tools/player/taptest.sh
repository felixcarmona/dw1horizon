#!/bin/sh
# Drives Horizon Play in tap mode headless: warps to a scene by poking RAM, sends clicks, writes a PNG of the last frame.
#   tools/player/taptest.sh SCENE FRAMES OUT.png "CLICKS" [EXTRA_PRESS]
# SCENE: forest | gym | duel | egg | fish | shop | map:HHHH   (see docs/player-tap-testing.md for what each one is and how to go on)
# CLICKS: frame:x:y:len[:x2:y2],...   (window pixels, window 768x576; a tap at frame F lasts len frames; x2:y2 = drag end)
# EXTRA_PRESS: pad presses appended to the boot ones, ",frame:mask:len,..." (8 = Confirm: opens the talk in front of you)
# Needs: BUNDLE (a `tools/player/build.py` output dir), CUE (the built disc, .cue), SAVES (a dir with a memory card
# holding a started game and settings.txt with `tap_mode 1`), ELFMAP (the build's SLUS_010.32.elf.map).
# Only the screenshot at the last frame is taken: run again with other FRAMES to see another moment.
set -e
REPO=$(cd "$(dirname "$0")/../.." && pwd)
: "${BUNDLE:?}" "${CUE:?}" "${SAVES:?}" "${ELFMAP:?}"
SCENE=$1 FRAMES=$2 OUT=$3 CLICKS=$4 EXTRA=$5
# the title screen to the field with the card's save: taps and presses the game needs (frame:mask:len)
BOOT="1000:3:10,1300:3:10,2100:5:6,2200:8:10,2400:8:10,2600:8:10,2800:8:10"
sym() { grep -E "0x[0-9a-f]+ +$1\$" "$ELFMAP" | head -1 | awk '{print $1}' | sed 's/0x//'; }
hex() { printf "%x" "$1"; }
EXIT=${EXIT:-00}   # arrival entry of the warp (the card machine needs 01)
WARP="3400:$(sym CURRENT_EXIT):$EXIT,3400:$(sym TAMER_SUB_STATE):00,3400:$(sym TAMER_STATE):05"
map() { echo "3400:$(sym TARGET_MAP):$1,$WARP"; }
case $SCENE in
  forest) P=$(map 0000) ;;                       # Native Forest: wild battle recipe in the doc
  gym)    P="4500:$(hex $((0x$(sym MAP_COLLISION_DATA) + 8254))):51,$(map 7000)" ;;  # Green Gym; tile poke opens the way to the machine
  duel)   P="3400:$(hex $((0x$(sym SCRIPT_STATE) + 0x159 + 26))):03,4500:$(hex $((0x$(sym MAP_COLLISION_DATA) + 5337))):53,$(map d800)" ;;  # card machine
  egg)    P="4800:$(hex $((0x$(sym PARTNER_PARA) + 0x48))):ffff,$(map 0000)" ;;      # partner lifetime 0xffff: dies of old age -> egg box
  fish)   P="3400:$(hex $((0x$(sym SCRIPT_STATE) + 250))):20,$(map 0800)" ;;         # rod in the bag, pond map
  shop)   P=$(map 7700) ;;
  map:*)  P=$(map "${SCENE#map:}") ;;
  *) echo "unknown scene $SCENE" >&2; exit 2 ;;
esac
[ -n "${POKES:-}" ] && P="$P,$POKES"   # POKES: more frame:addr:value pokes
# a run writes to the saves folder (memory card, settings): every run gets its own copy, so runs never change each other's start
RUNSAVES=$(mktemp -d)
trap 'rm -rf "$RUNSAVES"' EXIT
cp -r "$SAVES"/. "$RUNSAVES"/
OUT=$(realpath -m "$OUT")
cd "$BUNDLE"
SDL_AUDIODRIVER=dummy timeout 900 xvfb-run -a -s "-screen 0 800x600x24" ./horizon-play "$CUE" --saves "$RUNSAVES" --tap \
  --frames "$FRAMES" --press "$BOOT$EXTRA" --screenshot "$OUT.ppm" --poke "$P" --click "$CLICKS" $HPARGS 2>&1 | grep "tap:" | tail -12 || true
${PYTHON:-python3} -c "
import sys; sys.path.insert(0, sys.argv[3])
from tools.image import Image
raw = open(sys.argv[1], 'rb').read()
tok, i = [], 2                                   # P6 header: width, height, maxval, then the pixels
while len(tok) < 3:
    while raw[i:i + 1].isspace(): i += 1
    j = i
    while not raw[j:j + 1].isspace(): j += 1
    tok.append(int(raw[i:j])); i = j
w, h, _ = tok
im = Image.new('RGB', (w, h)); im.putdata([tuple(raw[i + 1 + 3 * k:i + 4 + 3 * k]) for k in range(w * h)])
im.save(sys.argv[2])" "$OUT.ppm" "$OUT" "$REPO"
rm -f "$OUT.ppm"
