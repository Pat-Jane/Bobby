#!/usr/bin/env bash
# Builds Bobby for web pages: bobby.js and bobby.wasm. Needs Emscripten (em++).
#
#     web/build.sh OUTPUT_FOLDER
#
# One thread and no shared memory, so that the page needs no special headers from its server.
set -euo pipefail
out=$(mkdir -p "$1" && cd "$1" && pwd)
cd "$(dirname "$0")/../src"
mapfile -t files < <(find . -name '*.cpp' ! -path './universal/*' ! -name main.cpp)
em++ -std=c++17 -O3 -flto -DNDEBUG -fno-exceptions -funroll-loops \
    -msimd128 -msse4.1 -DIS_64BIT -DUSE_POPCNT -DUSE_SSE2 -DUSE_SSSE3 -DUSE_SSE41 \
    -DNO_TABLEBASES -DNNUE_EMBEDDING_OFF -DUSE_SLOPPY_ATOMICS -DSINGLE_THREADED -DARCH=wasm32 \
    -I. "${files[@]}" ../web/bobby.cpp -o "$out/bobby.js" \
    -sMODULARIZE -sEXPORT_NAME=createBobby -sENVIRONMENT=worker,node -sFORCE_FILESYSTEM \
    -sINITIAL_MEMORY=256MB -sALLOW_MEMORY_GROWTH -sSTACK_SIZE=8MB \
    -sEXPORTED_RUNTIME_METHODS=FS,ccall
ls -l "$out"
