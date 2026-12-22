# Research

Bobby exists to answer a question by playing games: which settings of Stockfish, tuned for long games, are wrong in short ones? This page describes how the question is studied, what has been tried, and how to carry on.

The answer so far has two parts. The clock is wrong by a lot below five seconds per side, and [a better plan](docs/TIME_MANAGEMENT.md) for it accounts for most of what Bobby gains. The constants of the search are nearly right. Of about a hundred changes that were screened, [one](docs/ADAPTIVE_SEARCH.md#what-has-earned-a-second-value) held up.

## Carrying on

```sh
python research/lab.py resume
```

This works through [`research/queue.txt`](research/queue.txt) from top to bottom. Finished work is skipped, and interrupted work continues at the game where it stopped, so the command can be stopped and repeated at any time. `--minutes 60` limits a session. The current state and the next steps are in [`research/STATE.md`](research/STATE.md).

## Experiments

<!-- experiments:start -->
| Id | Question | Conditions | Games | Result | Outcome |
| :-- | :-- | :-- | --: | --: | :-- |
| [SANITY](research/experiments/SANITY-mirror.json) | Do builds from two compilers play identical games at fixed nodes? | 8,000 nodes | 60 | 0.0 ± 0.0 Elo | measured |
| [T1](research/tuning/T1.json) | 65 constants together with SPSA | 12,000 nodes | 1,866 | too short to tell | stopped |
| [R1](research/experiments/R1-regret.json) | Does scoring moves with a deep search need fewer nodes than playing games? |  |  | no more precise | dropped |
| [H1](research/experiments/H1-history.json) | Do seven behaviours that upstream gave up for long games help short searches as a block? | 12,000 nodes | 400 | −3.5 ± 20.4 Elo | undecided |
| [S1](research/tuning/S1.json) | Which of 28 constants want another value when a search has only 12,000 nodes? | 12,000 nodes | 4,476 | 1 of 28 gain, 2 lose | measured |
| [S2](research/tuning/S2.json) | Which of 44 changes, time management included, help at 1+0.01? | 1+0.01 in nodes | 1,116 | 2 of 44 gain, 1 lose | measured |
| [S3](research/tuning/S3.json) | Which of 12 tunes for long games should be taken back at 1+0.01, and which of 36 other changes help? | 1+0.01 in nodes | 402 | 3 of 48 gain, 3 lose | measured |
| [L1](research/tuning/L1.json) | Do upstream's constants from before its tunes for long games suit 1+0.01 better? | 1+0.01 in nodes | 200 | both together −49 ± 37 Elo | dropped |
| [H2](research/experiments/H2-prior.json) | Move ordering tables that start with experience |  |  | −10% nodes for two moves, then nothing | dropped |
| [T2](research/tuning/T2.json) | How much more time per move is worth spending at 1+0.01? | 1+0.01 in nodes | 238 | 8 directions | measured |
| [J1](research/tuning/J1.json) | Search and time management at 1+0.01, 44 directions together | 1+0.01 in nodes | 572 | the model did not predict new games | dropped |
| [K1](research/tuning/K1.json) | Do the best supported changes hold as blocks: more time per move, a later time limit, and eight search constants? | 1+0.01 in nodes | 482 | 2.5 times the time per move: about +23 Elo | kept |
| [K2](research/tuning/K2.json) | Twice the time per move, a later limit, and six search changes, each with an effect of its own | 1+0.01 in nodes | 1,048 | twice the time per move: +25 ± 11 Elo | kept |
| [H3](research/experiments/H3-warm-start.json) | Starting the iterations where the last search left off |  |  | no extra depth | dropped |
| [K3](research/tuning/K3.json) | A time plan with measured lag, twice the time for very short moves, and four search changes | 1+0.01 in nodes | 466 | 1 of 6 gain, 0 lose | measured |
| [V1](research/experiments/V1-ultrabullet.json) | Bobby 0.1.0 against its upstream version at 1+0.01 | 1+0.01 in nodes | 3,000 | +21.1 ± 6.6 Elo | measured |
| [V3](research/experiments/V3-sf19.json) | Bobby 0.1.0 against Stockfish 19 at 1+0.01 | 1+0.01 in nodes | 1,000 | +34.5 ± 11.9 Elo | measured |
| [V5](research/experiments/V5-chess960.json) | Bobby 0.1.0 against its upstream version in Chess960 | 1+0.01 in nodes | 400 | +36.6 ± 15.1 Elo | measured |
| [V2](research/experiments/V2-bullet.json) | Bobby 0.1.0 against its upstream version at 2+0.02 | 2+0.02 in nodes | 2,000 | +15.3 ± 7.7 Elo | measured |
| [SPEED](research/experiments/SPEED-1.json) | Nodes per second of Bobby 0.1.0, its upstream version and Stockfish 19 |  |  | +2.5% ± 5.2 | measured |
| [D1](research/experiments/D1-sudden-death.json) | Bobby's first time plan without an increment, at 2+0 | 2+0 in nodes | 600 | −1.7 ± 14.5 Elo | measured |
| [D2](research/experiments/D2-share.json) | A fixed share of the clock without an increment, at 60+0 | 60+0 in nodes | 56 | −18.6 ± 40.0 Elo | dropped |
| [V7](research/experiments/V7-real-clock.json) | Bobby 0.1.0 against its upstream version at 1+0.01 with a real clock | 1+0.01 real clock | 600 | +32.5 ± 15.0 Elo | measured |
| [V4](research/experiments/V4-threads.json) | Bobby 0.1.0 against its upstream version with two threads | 2+0.02 in nodes | 288 | −20.5 ± 22.7 Elo | flawed, see V9 |
| [V9](research/experiments/V9-threads.json) | Bobby 0.1.0 against its upstream version with two threads | 2+0.02 in nodes | 1,000 | +9.4 ± 11.4 Elo | measured |
| [V8](research/experiments/V8-no-increment.json) | A time plan of Bobby's own without an increment, at 15+0 | 15+0 in nodes | 500 | −15.3 ± 14.3 Elo | dropped |
| [V6](research/experiments/V6-blitz.json) | Bobby 0.1.0 against its upstream version at 10+0.1 | 10+0.1 in nodes | 500 | +5.6 ± 14.9 Elo | measured |
| [V10](research/experiments/V10-no-increment.json) | Bobby 0.1.0 against its upstream version at 15+0 | 15+0 in nodes | 500 | −6.3 ± 13.8 Elo | measured |
<!-- experiments:end -->

Each row links to its record: the engines with their source revision and checksum, compiler, hardware, limits, openings, settings and the results by pair of games. Where an experiment tested an expectation, the record states it as it was written before the first game.

## Method

An idea passes through up to four stages, each one more expensive than the last.

1. **Screening.** [`spsa.py screen`](research/spsa.py) tests dozens of changes in the same games. In every pair of games, each change is switched on for one side, chosen at random, and off for the other. Averaged over many pairs the other changes cancel out, so the price of a screening does not grow with the number of ideas. It says which direction is worth following and is not precise enough to accept anything.
2. **Repetition.** What looked good is screened again, in smaller groups and in new games. With dozens of changes in one screen, some always look good by chance, so this stage rejects most of them.
3. **Tuning.** Values that survive can be refined with [`spsa.py run`](research/spsa.py), the method Fishtest uses. Changes to the clock are first replayed on recorded games with [`clock.py`](research/clock.py), which needs a few dozen games instead of thousands.
4. **Verification.** The release candidate plays Stockfish from openings that no earlier stage has seen, for a number of games fixed beforehand. Only these matches appear in [BENCHMARKS.md](BENCHMARKS.md), whatever their result.

Most games use a fixed number of nodes per move, or a clock that counts nodes instead of milliseconds (`--node-clock`, 1,000 nodes for each). On one thread, their results do not depend on what else the computer is doing. A release also plays matches with a real clock, to be sure that the measured gains exist outside the laboratory and that no game is lost on time.

**A flaw in the early games.** Up to and including the first verification match, the program that plays games with a clock in nodes went on after a threefold repetition or fifty moves, where the rules call a draw. This held for both sides alike. In V1 it affected 209 of 3,000 games, and five of them had another result because of it. V1 has been corrected, move by move, to what the rules give, which took it from +21.5 to +21.1 Elo. The screens were left as they are, since they only choose what to test next.

## What upstream's history says

Stockfish's commit messages publish the results of tests that failed as well as those that passed, and that is where Bobby's hypothesis comes from:

- Since 2024, patches are accepted that lose short games as long as they win long ones. Examples with published numbers are in [docs/ADAPTIVE_SEARCH.md](docs/ADAPTIVE_SEARCH.md#the-observation).
- Several times a year most constants of the search are tuned together at 60+0.6 on eight threads. Where a commit message also gives results for shorter games, the gain shrinks with the time control and turns into a loss:

| Tune | Short | Long | Very long, eight threads |
| :-- | --: | --: | --: |
| `d9fd5165`, November 2025 | −0.3 ± 1.1 | +2.6 ± 1.5 | +7.2 ± 2.7 |
| `e6d04b4e`, February 2026 | −5.6 ± 2.7 | | +3.0 ± 1.6, +4.1 ± 2.0 |
| `a12dc6cc`, May 2026 | −1.5 ± 1.5 | | +1.4 ± 1.0, +2.4 ± 1.4 |

  Elo, computed from the pair counts in the commit messages. Short is 10+0.1 and long 60+0.6, both on one thread. Sequential tests stop when they are ahead, so the gains are somewhat too high.
- Several of the largest effects concern the last plies of the tree: whether a node with little depth left is searched, reduced or handed to quiescence search. They matter most when the tree is shallow, because then most nodes are of that kind.

## Where short games are decided

[`phases.py`](research/phases.py) lets an engine judge every position of a match. That shows when one side pulls ahead. These are the 3,000 games of V1, with the verdicts fitted to the results:

| After move | 10 | 20 | 30 | 40 | 50 | 60 | End |
| :-- | --: | --: | --: | --: | --: | --: | --: |
| Score that Bobby can expect | 53.0% | 55.2% | 56.0% | 55.6% | 54.2% | 53.7% | 53.0% |

Up to move 30 Bobby spends more time than Stockfish and gains. After that it spends less and gives half of the gain back. Each step divided by the difference in time gives the value of doubling the time of one move. It is 0.35 ± 0.06 percent of a point in moves 1 to 10, 0.38 ± 0.12 in moves 11 to 20, 0.31 ± 0.18 in moves 31 to 40 and 0.56 ± 0.13 in moves 41 to 50. Nothing in these numbers suggests that early moves matter more.

The match V8 does. At 15+0 Bobby had less time than Stockfish for each of the first thirty moves and more for the later ones. If time were worth the same everywhere, that would have come to the same, but Bobby scored −15.3 ± 14.3 Elo. The two results disagree, and [the best time plan depends on the answer](docs/TIME_MANAGEMENT.md#how-much-is-left). [`worth.py`](research/worth.py) measures it directly.

## Ideas that did not work

Kept here so that nobody has to repeat them without knowing.

**Restoring old behaviour as a block.** Seven settings that upstream had given up for the benefit of long games were switched back on for small searches. After 400 games at 12,000 nodes per move the set scored −3.5 ± 20.4 Elo. The value of a setting depends on the ones around it, and those had been retuned since. This is why the later experiments measure each change separately.

**Going back to older constants.** The table above suggests a simple source of values for short searches: the ones upstream had before it tuned for long games. [`lineage.py`](research/lineage.py) follows about 170 constants through the twelve joint tunes since January 2025, even where the code around them changed. With all twelve taken back, 200 games at 1+0.01 gave −49 ± 37 Elo. The code has been rewritten between the tunes, and its constants belong together.

**Scaling recorded clocks up.** Games of 15 seconds or a minute take long to record, so games at 5+0 were replayed at 60+0. On paper, a plan that gives every move the same share of the clock then had 15 to 30% more nodes per move than Stockfish's. In real games at 60+0 (D2) it ended with half of its minute unused and stood at −19 ± 40 Elo when the match was stopped after 56 games. A move uses 1.7 times its plan at 5+0 and 1.3 times at 15+0, because longer searches settle on a move sooner. The replay had assumed the same factor for both. Stockfish's plan makes up for this effect, and most of the flaw that the replay had found in it does not exist. The tool now contains a curve for it, fitted to 44,000 recorded moves, and predicts the clocks of games it has not seen.

**A time plan without an increment.** Bobby's plan uses the time that Stockfish sets aside for delays. In games without an increment the late moves need that time, so for a while Bobby took three quarters of Stockfish's share for each move there. Replays gave it as many nodes per move as Stockfish's plan at 5+0 and 15+0, and a few more at 60+0. In games at 15+0 it scored −15.3 ± 14.3 Elo (V8). Version 0.1.0 uses Stockfish's plan when there is no increment.

**A model of all constants at once.** [`surface.py`](research/surface.py) fits one model, the Elo of a setting, to every pair of games played so far, and plays the next pair where the best setting may still be. After 286 pairs with 44 directions (J1) its predictions were compared with games that it had not seen. They had nothing to do with the results. The effects of single constants are a few Elo, and a few thousand games cannot tell them apart, however cleverly they are combined.

**A warm start.** When a move has been played, much of the next search repeats what the hash table already knows. In short games these first iterations take 27% of all nodes. H3 let the search begin at a greater depth. It reached the same final depth with the same number of nodes: the early iterations were not wasted, they fill the tables that order the moves later.

**Tables that start with experience.** Before a game, the tables that order the moves are filled with one constant each, and a short search leaves most entries untouched. [`prior.py`](research/prior.py) replaced the constants with averages from 300 earlier games. The first two searches of a game then needed roughly a tenth fewer nodes to reach the same depth. From the sixth move on there was no difference, because the tables had filled up by themselves. That is too little for a table of a megabyte.

**Judging a search by its regret.** Instead of playing whole games, each engine picked a move in many positions, and a much deeper search scored the difference between the two moves. The hope was to need fewer nodes for the same certainty. As a check, a search of 16,000 nodes was compared with one of 11,000. The method did see the difference, but its uncertainty per node spent was no better than that of ordinary games, and it depends on an assumption about the judge that games do not need. It was dropped.

## The tools

| Command | Purpose |
| :-- | :-- |
| `lab.py build NAME [--ref COMMIT] [--patch FILE]` | Compile an engine from a commit or from the working tree, with its checksum and bench signature on record |
| `lab.py speed A B` | Compare nodes per second in alternating runs |
| `lab.py sprt ID CANDIDATE REFERENCE` | Sequential test, by default between 0 and 5 Elo |
| `lab.py match ID CANDIDATE REFERENCE` | Match of fixed length. With `--both-clocks` each engine also knows how much time the other has left, which a clock in nodes normally hides |
| `lab.py replay ID ENGINE` | Play some games of a finished match again with another build. If every move is the same, the result holds for that build too |
| `lab.py resume` | Continue the queue |
| `lab.py report` | Rebuild the tables and charts of the documents and the website |
| `spsa.py screen`, `effects` | Measure many changes at once, and show what each is worth |
| `surface.py run`, `show` | Tune many directions together with a model of all games. See above for why it is no longer used |
| `spsa.py run`, `show`, `apply` | Tune parameters with SPSA, show them, write them into `src/adaptive.h` |
| `pgn.py ID` | Write the games of a match with a clock in nodes as PGN |
| `lineage.py table` | List how upstream's tunes changed each constant |
| `phases.py ID` | Let an engine judge every position of a match, to see in which part of the game each side gives ground |
| `worth.py run`, `show` | Measure what more time is worth at each stage of the game |
| `clock.py record`, `replay` | Record how engines use their clock, and replay the games with another time plan, at another time control or with lag |
| `prior.py` | Average the move ordering tables over many games and measure what they save. Needs the engine patch in `research/patches` |
| `profile.py ENGINE` | Sample where the engine spends its time (Windows) |
| `tests/stress.py ENGINE` | Search random positions with random settings, to find crashes, failed assertions and memory that grows |
| `tests/board.py ENGINE` | Compare the rules of chess as the lab applies them with the engine, in random games |

Engine changes of rejected experiments that would be hard to write again are kept in [`research/patches`](research/patches). They apply to version 0.1.0 with `git apply`.

The tools need Python 3.9 or newer. `surface.py` and `prior.py` also need numpy. Results worth keeping go to `research/`, which is part of the repository. Engines, games and logs go to `work/`, which is not.

## Setting up

On Windows the tools expect the following below `work/`. On Linux and macOS the compilers of the system are used and the first line is not needed.

| Folder | Content |
| :-- | :-- |
| `work/msys64` | [MSYS2](https://www.msys2.org) with `make`, `mingw-w64-ucrt-x86_64-gcc`, and from the CLANG64 environment `mingw-w64-clang-x86_64-clang`, `-lld` and `-llvm` |
| `work/tools/fastchess` | A release of [Fastchess](https://github.com/Disservin/fastchess/releases) |
| `work/books` | `UHO_Lichess_4852_v1.epd` and any other book from [official-stockfish/books](https://github.com/official-stockfish/books), unpacked |

The network is downloaded by the first build. Tuning needs an engine whose parameters are UCI options:

```sh
python research/lab.py build bobby-tune --define=-DBOBBY_TUNE
```
