# Time management in short games

Most of Bobby's strength in very short games comes from the clock. The code is in [`src/timeman.cpp`](../src/timeman.cpp), and the constants are at the end of the table in [`src/adaptive.h`](../src/adaptive.h).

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

**Spend it early.** Below 12 ms per move, Bobby takes one and a half times the planned time. The factor fades out towards 120 ms, on a logarithmic scale. Early moves decide more games than late ones, and later the increment carries on alone. Without an increment this would be harmful, so the factor shrinks when the increment is less than half of the plan.

Games with a number of moves per period keep Stockfish's plan. Replayed at 40 moves in two seconds, the changes above cost more time than they gained.

## How the numbers were found

Telling two time plans apart takes thousands of games. [`research/clock.py`](../research/clock.py) needs a few dozen. It records how long every move took compared with its plan, and replays the games with other formulas. The result is the gain in search effort per move, as a power of two:

```sh
python research/clock.py record 1+0.01 --engine bobby
python research/clock.py replay 1+0.01 --optimum 1024,1536,2048 --horizon 15,25
```

| Time control | More nodes per move | Lowest clock, Stockfish | Lowest clock, Bobby |
| :-- | --: | --: | --: |
| 1+0.01 | 23% | 157 ms | 110 ms |
| 2+0.02 | 12% | 128 ms | 120 ms |
| 2+0 | 1% | 63 ms | 55 ms |
| 5+0.05 | 7% | 90 ms | 150 ms |
| 10+0.1 | 2% | 136 ms | 200 ms |

These are weighted geometric means, in which early moves count for more. A replay cannot know what a longer search would have found, so the plan also had to win games. The matches are in [BENCHMARKS.md](../BENCHMARKS.md). Afterwards the final version was recorded in 48 games at 1+0.01. It used its time as the replay had said:

| Moves | 1–10 | 11–20 | 21–30 | 31–40 | 41–50 | 51–60 |
| :-- | --: | --: | --: | --: | --: | --: |
| Stockfish, ms per move | 26.8 | 26.2 | 23.3 | 20.6 | 18.6 | 13.8 |
| Bobby, replayed | 47.7 | 37.8 | 26.1 | 15.2 | 10.5 | 9.9 |
| Bobby, recorded | 44.6 | 37.5 | 27.8 | 16.5 | 10.9 | 9.9 |

All of this was measured with a clock that counts 1,000 nodes as a millisecond, so nothing else on the computer could disturb it.

## Turning it off

`setoption name Adaptive Search value false` restores Stockfish's plan. A regression test plays twelve moves with that setting and compares the nodes used with Stockfish's.
