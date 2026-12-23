<p align="center">
  <a href="https://pat-jane.github.io/Bobby/"><img src="docs/assets/banner.gif" alt="Bobby. A deeper move. An open-source chess engine built on Stockfish." width="100%"></a>
</p>

<p align="center">
  <a href="https://pat-jane.github.io/Bobby/">Website</a> &nbsp;·&nbsp;
  <a href="https://pat-jane.github.io/Bobby/play/">Play</a> &nbsp;·&nbsp;
  <a href="https://github.com/Pat-Jane/Bobby/releases">Download</a> &nbsp;·&nbsp;
  <a href="BENCHMARKS.md">Benchmarks</a> &nbsp;·&nbsp;
  <a href="RESEARCH.md">Research</a> &nbsp;·&nbsp;
  <a href="docs/BUILDING.md">Building</a>
</p>

<p align="center">
  <a href="https://github.com/Pat-Jane/Bobby/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/Pat-Jane/Bobby/ci.yml?branch=main&style=flat-square&label=build&labelColor=080807&color=5b5a56" alt="Build status"></a>
  <a href="https://github.com/Pat-Jane/Bobby/releases"><img src="https://img.shields.io/github/v/release/Pat-Jane/Bobby?include_prereleases&style=flat-square&label=release&labelColor=080807&color=5b5a56" alt="Latest release"></a>
  <a href="Copying.txt"><img src="https://img.shields.io/badge/license-GPLv3-5b5a56?style=flat-square&labelColor=080807" alt="Licence: GPLv3"></a>
</p>

Bobby is a UCI chess engine derived from [Stockfish](https://github.com/official-stockfish/Stockfish). It keeps Stockfish's search, neural network and speed, and looks for the settings that are right in long games and wrong in short ones. So far that is mostly the clock. In a game of one second per side, Stockfish leaves a quarter of its time unused. Bobby spends it.

<!-- summary:start -->
Against the Stockfish version it is based on, Bobby scored +21.1 ± 6.6 Elo at 1+0.01, +15.3 ± 7.7 Elo at 2+0.02, +5.6 ± 14.9 Elo at 10+0.1 and −6.3 ± 13.8 Elo at 15+0, in 6,000 games. Other matches gave +32.5 ± 15.0 Elo with a real clock at 1+0.01, +9.4 ± 11.4 Elo with two threads at 2+0.02 and +36.6 ± 15.1 Elo in Chess960 at 1+0.01, in 2,000 games. Against Stockfish 19, Bobby scored +34.5 ± 11.9 Elo at 1+0.01, in 1,000 games. The matches at 10+0.1, at 15+0 and with two threads did not settle which engine is stronger.
<!-- summary:end -->

This is an experimental release. The gain comes from very short games, and it shrinks as games get longer. In long analyses Bobby is as strong as the Stockfish version it is based on, not stronger.

## Install

Windows, in PowerShell:

```powershell
irm https://pat-jane.github.io/Bobby/install.ps1 | iex
```

Linux and macOS:

```sh
curl -fsSL https://pat-jane.github.io/Bobby/install.sh | sh
```

The script picks the build for your processor, verifies its checksum and prints the path to add to your chess interface. Archives for nine kinds of processor are on the [releases page](https://github.com/Pat-Jane/Bobby/releases), and [docs/INSTALLING.md](docs/INSTALLING.md) says which one is yours. Bobby has no board of its own. Use it in any interface that speaks UCI.

## What is different

- **A time plan for short games with an increment.** Stockfish sets 10 ms aside for delays on each of the next 50 moves. Bobby measures what a move really loses, plans with that, and keeps a small reserve instead. It also spends more on the early moves. The effect is large at one second per side and fades out above five. Without an increment the plan is Stockfish's. [Time management](docs/TIME_MANAGEMENT.md)
- **Budget-adaptive search.** 148 constants of the search can take a second value while a search is small. Before every iteration Bobby blends the two by the logarithm of the nodes searched so far, and from two million nodes on it uses only Stockfish's values. About a hundred changes were tested, and one constant has earned its second value. [Adaptive search](docs/ADAPTIVE_SEARCH.md)
- **An off switch.** `setoption name Adaptive Search value false` gives back Stockfish's search and time plan, node for node. A test checks that on every build.
- **A research lab.** The tools that found the values are in the repository, with the record of every experiment, including those that failed. One command continues the work.

Everything else is Stockfish's: principal variation search with its pruning and reductions, the NNUE network `nn-f12a5c2e781c`, lock-free parallel search, Syzygy tablebases, Chess960.

## Results

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="site/assets/charts/elo-dark.svg">
  <img src="site/assets/charts/elo-light.svg" alt="Elo difference of Bobby by time control, with 95% intervals" width="860">
</picture>

<!-- results:start -->
| Time control | Threads | Against | Games | Won | Drawn | Lost | Elo, 95% interval | Likelihood of superiority |
| :-- | --: | :-- | --: | --: | --: | --: | --: | --: |
| 1+0.01 in nodes | 1 | Stockfish dev | 3,000 | 854 | 1,474 | 672 | **+21.1** ± 6.6 | >99.9% |
| 1+0.01 real clock | 1 | Stockfish dev | 600 | 183 | 290 | 127 | **+32.5** ± 15.0 | >99.9% |
| 2+0.02 in nodes | 1 | Stockfish dev | 2,000 | 547 | 994 | 459 | **+15.3** ± 7.7 | >99.9% |
| 10+0.1 in nodes | 1 | Stockfish dev | 500 | 131 | 246 | 123 | **+5.6** ± 14.9 | 76.8% |
| 15+0 in nodes | 1 | Stockfish dev | 500 | 104 | 283 | 113 | **−6.3** ± 13.8 | 18.7% |
| 2+0.02 in nodes | 2 | Stockfish dev | 1,000 | 258 | 511 | 231 | **+9.4** ± 11.4 | 94.7% |
| 1+0.01 in nodes, Chess960 | 1 | Stockfish dev | 400 | 70 | 302 | 28 | **+36.6** ± 15.1 | >99.9% |
| 1+0.01 in nodes | 1 | Stockfish 19 | 1,000 | 318 | 463 | 219 | **+34.5** ± 11.9 | >99.9% |
<!-- results:end -->

Same processor, threads, hash, compiler and flags for both sides, every opening played with both colours, no tablebases. [BENCHMARKS.md](BENCHMARKS.md) has the conditions, the speed comparison and what these numbers do not say.

## Architecture

```
 position ──► iterative deepening ──► best move
                 │        ▲
   blend the     │        │  hash table, move and
   constants     ▼        │  correction histories
             alpha-beta search ──► quiescence search
                                        │
                                        ▼
                         NNUE: pieces, threats, pawn pairs
                          1,024 → 32 → 32 → 1, per side to move
```

| Path | Content |
| :-- | :-- |
| [`src/adaptive.h`](src/adaptive.h) | Bobby's parameter table and the blending |
| [`src/timeman.cpp`](src/timeman.cpp) | Time management, with Bobby's plan for short games |
| [`src/search.cpp`](src/search.cpp) | Search, with the places where the parameters act |
| [`src/nnue`](src/nnue) | Evaluation network, as in Stockfish |
| [`research`](research) | Lab, tuner, experiment records, current state |
| [`tests`](tests) | Upstream's tests and Bobby's own, `tests/bobby.py` |
| [`site`](site), [`tools`](tools) | Website, artwork and the scripts that draw them |

## Continue the research

```sh
python research/lab.py resume
```

This picks up the experiment queue where it stopped. It runs at reduced priority, so your own programs come first. [RESEARCH.md](RESEARCH.md) explains the method and the tools, and [ROADMAP.md](ROADMAP.md) says what comes next.

## Contributing

Ideas, results and patches are welcome, results that disagree with the ones above most of all. [CONTRIBUTING.md](CONTRIBUTING.md) says how a change is tested.

## Credits and licence

Bobby exists because of the [Stockfish developers](AUTHORS) and the volunteers who donate computing time to [Fishtest](https://tests.stockfishchess.org). Nearly all of its code and its neural network are theirs. The network was trained by them on data from the [Leela Chess Zero](https://lczero.org) project, released under the [ODbL](https://opendatacommons.org/licenses/odbl/). Bobby is an independent project, not affiliated with or endorsed by Stockfish.

Free software under the [GNU General Public License, version 3](Copying.txt). Each release contains its complete source code.
