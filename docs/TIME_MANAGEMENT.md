# Time management in short games

Most of Bobby's strength in very short games comes from the clock. All of this concerns games with an increment. The code is in [`src/timeman.cpp`](../src/timeman.cpp), and the constants are at the end of the table in [`src/adaptive.h`](../src/adaptive.h).

## The observation

Stockfish has an option called `Move Overhead`, 10 ms by default. It stands for the time that a move loses outside the search, in the chess interface or on the network. When Stockfish plans a move, it looks 50 moves ahead and sets this overhead aside for each of them:

```
time to plan with = clock + 49 * increment - 52 * Move Overhead
```

With minutes on the clock half a second does not matter. With one second it is half of what the clock shows. Interfaces on the same computer lose far less than 10 ms, so most of that time is never used. In recorded games of Stockfish against itself, this much was left over at the end:

| Time control | Received per side | Left at the end | |
| :-- | --: | --: | --: |
| 1+0.01 | 1,500 ms | 360 ms | 24% |
| 2+0.02 | 3,068 ms | 385 ms | 13% |
| 5+0.05 | 7,794 ms | 543 ms | 7% |
| 10+0.1 | 15,765 ms | 874 ms | 6% |

This is no oversight on Stockfish's part. Its time management is tuned at ten seconds per side and more, and the large overhead protects it from losing on time.

## What Bobby does

**Measure the lag.** When Bobby has moved, it knows what its clock should show at the next move. The difference to what it really shows is the time that was lost. Bobby plans the coming moves with the average of that, plus one millisecond. The limit for the move at hand still keeps the whole `Move Overhead`, or the measured lag if that is larger. On a slow connection this makes Bobby more careful than before.

**Plan at least 25 moves ahead.** With less than a second left, Stockfish shortens its horizon in proportion, down to nothing. Bobby stops at 25.

**Keep a reserve.** Planning closer to the end needs room for the hiccups of a computer. Bobby does not touch the last 90 ms, or 9% of the longest time the clock has shown if that is less.

**Spend it early.** Below 12 ms per move, Bobby takes one and a half times the planned time. The factor fades out towards 120 ms, on a logarithmic scale. Every game has early moves and not every game has late ones, and later the increment carries on alone. Without an increment this would be harmful, so the factor shrinks when the increment is less than half of the plan.

An engine that spends early is behind on the clock. Stockfish slows down in that case, by up to nine tenths of the difference, and this would take back a fifth of the gain. The rule therefore fades out where the factor fades in.

**Leave other games alone.** Without an increment, late moves live on the time that Stockfish sets aside. Bobby had a plan for these games too. It used that time as well and took less for each move, and on paper it gave as many nodes per move as Stockfish's. In a match at 15+0 it scored −15.3 ± 14.3 Elo ([V8](../research/experiments/V8-no-increment.json)), so it was removed. The changes above apply in full from an increment of half a percent of the clock on. Below that they fade out, and without an increment the plan is Stockfish's.

Games with a number of moves per period keep Stockfish's plan as well. Replayed at 40 moves in two seconds, the changes above cost more time than they gained.

## How the numbers were found

Telling two time plans apart takes thousands of games. [`research/clock.py`](../research/clock.py) needs a few dozen. It records how long every move took compared with its plan, and replays the games with other formulas. Longer searches settle on a move sooner and use less of their plan, on average 2.4 times a plan of 9 ms and 0.9 times one of a second, and the replay takes that into account. The result is the gain in search effort per move, as a power of two:

```sh
python research/clock.py record 1+0.01 --engine bobby
python research/clock.py replay 1+0.01 --optimum 1024,1536,2048 --horizon 15,25
```

| Time control | More nodes, early moves count more | More nodes, all moves count the same | Lowest clock, Stockfish | Lowest clock, Bobby |
| :-- | --: | --: | --: | --: |
| 1+0.01 | 22% | 14% | 164 ms | 100 ms |
| 2+0.02 | 11% | 8% | 129 ms | 100 ms |
| 5+0.05 | 5% | 5% | 56 ms | 100 ms |
| 10+0.1 | 1% | 1% | 41 ms | 100 ms |

Both columns are geometric means of the nodes per move. The clock is read before the increment is added. In these replays the two plans play each other and know both clocks. A replay cannot know what a longer search would have found, so the plan also had to win games. The matches are in [BENCHMARKS.md](../BENCHMARKS.md).

As a check, the final version was recorded in 48 games at 1+0.01. The replay describes its use of time to within about 2%:

| Moves | 1–10 | 11–20 | 21–30 | 31–40 | 41–50 | 51–60 |
| :-- | --: | --: | --: | --: | --: | --: |
| Stockfish, ms per move | 26.8 | 26.2 | 23.3 | 20.6 | 18.6 | 13.8 |
| Bobby, replayed | 43.8 | 37.4 | 27.8 | 16.9 | 10.9 | 9.9 |
| Bobby, recorded | 44.6 | 37.5 | 27.8 | 16.5 | 10.9 | 9.9 |

All of this was measured with a clock that counts 1,000 nodes as a millisecond, so nothing else on the computer could disturb it. Such a clock hides one thing: an engine knows only its own nodes, so Stockfish cannot slow down when it is behind. With an increment this makes no difference to the gain, as replays with and without that rule show. Without one it does, and it would flatter Bobby. Matches without an increment therefore use [a small patch](../research/patches/both-clocks.patch) for both engines that tells them both clocks.

## How much is left

That depends on what more time is worth at each stage of the game. [`research/worth.py`](../research/worth.py) has measured it for searches of 20,000 nodes: doubling the time of one move gains [half a percent of a point in the first twenty moves and a tenth after move 40](../RESEARCH.md#what-more-time-is-worth). With these values, the chance that a move is still played and the spread between easy and hard moves, the best possible plan can be computed. Against Stockfish's plan it would gain, in Elo:

| Time control | Bobby 0.1.0 | Best plan by move number |
| :-- | --: | --: |
| 1+0.01 | 27 | 44 |
| 2+0.02 | 7 | 16 |
| 10+0.1 | 1 | 4 |
| 2+0 | 0 | 31 |
| 15+0 | 0 | 5 |

These are estimates from a model, not results, and only a rough guide. In matches Bobby 0.1.0 gained 21 ± 7 Elo at 1+0.01 and 15 ± 8 at 2+0.02. Two things follow:

- At 10+0.1 Stockfish's plan is close to the best one. More strength there has to come from the search.
- Without an increment there is something to gain in very short games. The plan that Bobby had for these games [lost](../research/experiments/V8-no-increment.json) because it did the opposite of what the values ask for: it gave the first thirty moves less time.

A plan that follows the values more closely is being tested. So are other rules for the moment when a search stops. Stockfish decides that well already. Against fixed times with the same average it scored +52.5 ± 13.4 Elo ([O2](../research/tuning/O2.json)).

## Turning it off

`setoption name Adaptive Search value false` restores Stockfish's plan. A regression test plays twelve moves with that setting and compares the nodes used with Stockfish's.
