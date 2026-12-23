# Building Bobby

You need GNU make, git and a C++17 compiler: GCC 9.3 or newer, or Clang 11 or newer.

```sh
git clone https://github.com/Pat-Jane/Bobby.git
cd Bobby/src
make -j profile-build
./bobby bench
```

The first build downloads the neural network (about 140 MB) and checks it against its hash. `profile-build` compiles twice: once to record which code runs most, once to optimise for it. `make -j build` skips that step and gives a slightly slower engine.

## Choosing the architecture

`ARCH=native` is the default and picks the instruction set of the machine you build on. For another machine, name it:

| `ARCH=` | Processors |
| :-- | :-- |
| `x86-64-avx512icl` | AMD Zen 4 and newer, Intel Ice Lake and newer |
| `x86-64-bmi2` | Intel Haswell and newer, AMD Zen 3 and newer |
| `x86-64-avx2` | any 64-bit processor with AVX2 |
| `x86-64` | any 64-bit Intel or AMD processor |
| `apple-silicon` | Apple M1 and newer |
| `armv8-dotprod`, `armv8` | 64-bit ARM, with and without dot product instructions |

`make help` prints the full list.

## Windows

Install [MSYS2](https://www.msys2.org), open its UCRT64 shell and run:

```sh
pacman -S --needed git make mingw-w64-ucrt-x86_64-gcc
```

Then build as above. The result is `bobby.exe`, with its icon and version details.

MSYS2 hides some AVX-512 features from `ARCH=native`. On a Zen 4 or Ice Lake processor, pass `ARCH=x86-64-avx512icl` yourself.

## Web pages

[`web/build.sh`](../web/build.sh) compiles Bobby to WebAssembly with [Emscripten](https://emscripten.org), as `bobby.js` and `bobby.wasm`. This build has one thread, needs no special headers from the server, and reaches the same bench as the others. The [page to play on](https://pat-jane.github.io/Bobby/play/) uses it. To try that page on your own computer:

```sh
make -C src net
web/build.sh site/play/engine
gzip -9 -n < src/nn-f12a5c2e781c.nnue > site/play/engine/nn-f12a5c2e781c.nnue.gz
python3 -m http.server --directory site
```

## Checking a build

```sh
python tests/bobby.py src/bobby      # rules, UCI, adaptive search and its off switch
cd src && ../tests/signature.sh      # bench signature
```

The bench signature is the number of nodes searched on a fixed set of positions. It is the same for every correct build of the same commit, on every platform. The commit that last changed the search names it in its message, as `Bench: ...`.

## Tuning builds

`make build CXXFLAGS=-DBOBBY_TUNE` exposes every adaptive parameter as a UCI option. It is slower and meant for [experiments](../RESEARCH.md) only.
