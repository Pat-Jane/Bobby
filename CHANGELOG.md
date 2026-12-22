# Changelog

Changes to Bobby itself. What Stockfish changed is in [its own history](https://github.com/official-stockfish/Stockfish/commits/master), and every entry here names the commit Bobby was based on at the time. Versions follow [semantic versioning](https://semver.org). Everything before 1.0 is experimental.

## 0.1.0, 21 December 2026

First release, based on Stockfish `358d1948` of the same day. Bench 2586089.

### Engine

- A different time plan for games without periods, which matters below about five seconds per side and in games without an increment. Bobby measures how much time a move loses outside the search and plans with that. Stockfish plans to lose the whole `Move Overhead`, 10 ms by default, on each of the next 50 moves.
- Up to 12 ms per move, Bobby spends one and a half times the planned time as long as there is an increment to live on later. The factor fades out towards 120 ms.
- With less than half a second left, it still plans at least 25 moves ahead, and it keeps up to 90 ms on the clock as a reserve.
- Without an increment, a move gets the same share of the clock at every time control. Stockfish's share grows with the time, so that at 60+0 two thirds of the clock are gone after twenty moves.
- Where Bobby spends early on purpose, it does not slow down for being behind on the clock.
- 148 constants of the search can take a second value for small searches. It applies in full up to 65,536 nodes and fades out at two million. One constant has earned a second value so far: null moves are tried at a margin of 300 instead of 368.
- New UCI option `Adaptive Search`. Switched off, the engine searches and uses its clock exactly like the Stockfish version it is based on.
- The `compiler` command prints which Stockfish commit the engine is derived from.

### Research

- A lab that builds engines, plays matches, screens many changes in the same games, tunes parameters, replays recorded clocks and writes the tables and charts of the documents. `python research/lab.py resume` continues its queue.
- The records of all experiments, including those that failed.

### Tests

- `tests/bobby.py`, 17 regression tests for the engine, the rules of chess and the protocol.
- `tests/stress.py`, random positions, limits, clocks and parameters, with a check that memory does not grow.
- `tests/board.py`, which compares the rules of chess in the lab with the engine's.
