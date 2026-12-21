# Budget-adaptive search

This is what Bobby adds to Stockfish's search. The code is in [`src/adaptive.h`](../src/adaptive.h) and in the places in [`src/search.cpp`](../src/search.cpp) that read it. The clock has [a page of its own](TIME_MANAGEMENT.md).

## The observation

A chess engine's search is full of constants: how far to reduce late moves, how large a margin allows a position to be skipped, when a forced move deserves an extension. Stockfish tunes them in millions of games. For some of them the best value depends on how long the search is. The Stockfish history is open about it. Source comments mark such constants as *scalers*, and commit messages show patches that lost games at short time controls and were accepted because they won at long ones:

| Upstream commit | Change | Short games (10+0.1) | Long games |
| :-- | :-- | --: | :-- |
| `40e0486d` | shallow nodes without a hash move no longer drop into quiescence search | −10.4 ± 2.5 | gained |
| `dabffbce` | larger reductions before pruning at former principal variation nodes | −5.0 ± 2.1 | gained |
| `8b32e482` | milder internal reductions | −2.9 ± 1.6 | gained |

With one constant for every search, that is the right decision. The question behind Bobby is whether the constant has to be the same for every search.

## The mechanism

Every adaptive parameter has two values: a *shallow* one, and a *deep* one that is always the upstream constant. Before each iteration of iterative deepening, Bobby takes the number of nodes *n* searched so far, by all threads, and blends the two on a logarithmic scale:

```
weight = clamp((21 - log2 n) / (21 - 16), 0, 1)
value  = deep + (shallow - deep) * weight
```

Up to 2^16 nodes (65,536) the shallow values apply in full. From 2^21 (about two million) every value is upstream's. The hash and history tables still hold what the smaller iterations left there, so the tree is not the one that Stockfish would have built. One processor core gets there in roughly two seconds.

The logarithm is computed in integers, so a search with a node limit gives the same result on every machine.

The rules that decide when to stop a search use the blended values of the iteration that has just ended. The time planned for a move has to be fixed before any node has been searched, so its two parameters follow the plan itself: they apply in full up to 12 milliseconds per move and fade out at 120.

A parameter whose two values are equal is a compile-time constant and costs nothing. The others are loaded from memory instead of being encoded in the instruction, which is too small a difference to measure in nodes per second.

## What has earned a second value

148 constants of the search can have two values. One of them does so far.

A null move gives the opponent a free move. If the position is still good enough after that, it is not searched any further. Stockfish tries this when the static evaluation exceeds beta by a margin of 368, minus terms for the depth and for an improving position. In small searches Bobby uses 300, so it tries null moves more often.

| Screen | Search per move | Pairs of games | Elo, 95% interval |
| :-- | --: | --: | --: |
| [S1](../research/tuning/S1.json) | 12,000 nodes | 2,238 | +11.6 ± 6.2 |
| [K2](../research/tuning/K2.json) | about 20,000 nodes | 524 | +8.3 ± 11.0 |
| [K3](../research/tuning/K3.json) | about 20,000 nodes | 233 | +8.2 ± 16.6 |

Going further, from 300 to 230, brought nothing (+0.6 ± 11.1 in S2).

This is less than the table at the top led us to expect. About a hundred other changes were screened, among them the opposite of what the three commits above did. Most of the early winners disappeared when they were tested again. Stockfish's constants are closer to the best ones for short searches than its commit messages suggest, probably because they were tuned together and suit each other. [RESEARCH.md](../RESEARCH.md) has the details.

## Turning it off

`setoption name Adaptive Search value false` gives the upstream search and the upstream time plan. The regression tests check this on every build by comparing the bench signature with the one upstream published.

## Changing a parameter

Each parameter is one line:

```cpp
X(razor, 339, 339, 120, 700)
//       shallow, deep, lowest and highest value for tuning
```

1. Give it a new shallow value, or add a line and read it in `search.cpp` as `ap.name`.
2. Test it: `python research/lab.py sprt X7-razor bobby-new bobby --nodes 20000`.
3. For many parameters at once, make a tuning build and use `research/spsa.py`.

Leave the deep value alone. It should change only when upstream changes it.
