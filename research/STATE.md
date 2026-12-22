# State of the project

Read this first when picking the work up again, by hand or with a coding assistant. It is updated at the end of every session. Last update: 2026-12-21.

## Where things stand

- Base: Stockfish `358d1948` (2026-12-21), bench 2363272. Bobby 0.1.0 has bench 2586089.
- 0.1.0 has two changes: a time plan for short games with an increment, and a lower margin for null moves in small searches. Everything else is Stockfish.
- The results that count are the matches V1 to V10 in `research/experiments/`, except two. V4 was a flawed test, and V9 repeats it. V8 tested a time plan without an increment that lost and was removed, and V10 repeats that match with the released engine. [BENCHMARKS.md](../BENCHMARKS.md) shows them.
- V1, V2, V3, V5, V7, V9 and SPEED-1 were made before that plan was removed, which does not concern games with an increment. `lab.py replay` played 100 games of V1, V2, V3 and V5 again with the final engine, and every move was the same.
- About a hundred other changes were screened. Read "Ideas that did not work" in [RESEARCH.md](../RESEARCH.md) before trying one of them again.

## Going on

`python research/lab.py resume` builds the engines, finishes the verification and then goes on with the next question in `queue.txt`. It can be stopped at any time. [ROADMAP.md](../ROADMAP.md) has the plan behind the queue.

Engines, books, toolchain and games are in `work/`, which is not in the repository. [RESEARCH.md](../RESEARCH.md#setting-up) lists what has to be there.

## Rules worth keeping

- Never compare engines by a real clock while the computer is in use. Fixed nodes and `--node-clock` do not care.
- Matches with several threads need free cores, also with `--node-clock`. The clock runs on for the other threads while one waits. `--concurrency` counts cores; run nothing else heavy next to them. V4 shows what happens otherwise.
- Without an increment, use `--both-clocks` and the engines with `-bc` in their name. With a plain clock in nodes, Stockfish cannot slow down when it is behind, and Bobby would look better than it is.
- The `holdout` openings are for verification only. Screens and tunes use `screen`. Write the first opening of every match into `queue.txt`, so that none is used twice. Used so far: `screen` 0 to 336,000 with gaps, `holdout` 0 to 63,000 with gaps.
- Fix the length of a verification match before it starts, and publish it whatever the result.
- Do not trust the winner of a screen at face value: with 28 changes, the best estimate is biased upwards. Repeat it in new games.
- A thousand games at 1+0.01 give an error of about 12 Elo, ten thousand about 4.
- The deep column of `src/adaptive.h` belongs to upstream.
- Replace an engine binary only when no match is using it. A match refuses to continue with another one.
