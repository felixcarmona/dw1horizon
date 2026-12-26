#!/usr/bin/env bash
# Net Harbor prototype: the what-the-island-forgot build plus the grey Pier screen (369), from recipe net-harbor-proto.
#   DEV=1 story/mods/net-harbor/build.sh      the same plus the dev hook (Tokomon warps to the Pier)
#   NAME=x ...                                another disc name (build/x.cue)
set -euo pipefail
cd "$(dirname "$0")/../../.."
NAME=${NAME:-net-harbor}
RECIPE=tools/derive/recipes/net-harbor-proto.json
export DERIVE_MAPS_RECIPE=$RECIPE
echo "== 1. maps"
python3 -m tools.derive build --recipe "$RECIPE" --out "build/$NAME" --steps maps,retouch --jobs "${DERIVE_JOBS:-$(nproc)}" ${DERIVE_ARGS:-}
echo "== 2. disc build/$NAME.cue"
eval "$(python3 -m tools.derive recipe-env "$RECIPE" --out "build/$NAME" $([ "${DEV:-0}" = 1 ] && echo --dev))"
REUSE_MODELS=${REUSE_MODELS:-1} tools/build-full.sh "$NAME"
