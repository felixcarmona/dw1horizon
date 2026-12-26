#!/usr/bin/env bash
# Net Harbor, phase 1 (grey-box): the everything disc, English only, plus the nine port screens (300-308) and the dev hook
# (Tokomon in Jijimon's house warps to the Dock). The recipe is made from everything.json by make-recipe.py.
#   story/mods/net-harbor/build.sh        the disc build/net-harbor.cue (DEV=1 is always on: the port is only reachable by the hook)
#   NAME=x ...                            another disc name (build/x.cue)
# `python3 -m tools.dev build --net-harbor` is the same with the developer build's cache, decomp tree and emulator.
set -euo pipefail
cd "$(dirname "$0")/../../.."
NAME=${NAME:-net-harbor}
RECIPE=${NET_HARBOR_RECIPE:-build/net-harbor-recipe.json}
python3 story/mods/net-harbor/make-recipe.py "$RECIPE"
export DERIVE_MAPS_RECIPE=$RECIPE DEV=1
echo "== 1. maps"
python3 -m tools.derive build --recipe "$RECIPE" --out "build/$NAME" --steps maps,retouch --jobs "${DERIVE_JOBS:-$(nproc)}" ${DERIVE_ARGS:-}
echo "== 2. disc build/$NAME.cue"
eval "$(python3 -m tools.derive recipe-env "$RECIPE" --out "build/$NAME" --dev)"
REUSE_MODELS=${REUSE_MODELS:-1} tools/build-full.sh "$NAME"
