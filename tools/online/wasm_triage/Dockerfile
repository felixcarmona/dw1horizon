# The image `dw-wasm:triage` that bootstrap.sh runs (clang 18 for wasm32 + wasm-ld, python3 for mips_div.py).
# Build:  docker build -t dw-wasm:triage tools/online/wasm_triage
# bootstrap.sh mounts the scratch tree at /w and this folder at /t, so nothing is copied into the image.
FROM ubuntu:24.04
RUN apt-get update \
 && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
      clang-18 lld-18 llvm-18 libclang-common-18-dev python3 ca-certificates \
 && ln -s /usr/lib/llvm-18/bin/clang /usr/local/bin/clang \
 && ln -s /usr/lib/llvm-18/bin/wasm-ld /usr/local/bin/wasm-ld \
 && rm -rf /var/lib/apt/lists/*
