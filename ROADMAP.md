# Roadmap

The aim is an engine that beats Stockfish on equal terms. The targets are +5, +10, +25, +50 and +100 Elo against the current Stockfish at 10+0.1 on one thread. A target counts as met when the whole 95% interval of a verification match lies above it. [BENCHMARKS.md](BENCHMARKS.md) shows where Bobby stands.

These are the next steps, in order of expected gain for the computing time they need.

## 1. More games for the search constants

Of about a hundred changes, one held up. For most of the others the measured effect is smaller than its error, and a thousand games cannot tell whether a change is worth +3 or −3. What can be done on one computer:

- Extend singular moves a little more readily in small searches. The thresholds for this were lowered in four screens (S2, S3, K2, K3) and scored above zero each time, +5.7 ± 6.6 Elo taken together. A sequential test of this one change is next in the queue.
- Measure the window in which the values are blended. It runs from 2^16 to 2^21 nodes by assumption.

## 2. Structure, not only constants

Whole techniques may be worth their cost at one size of search and not at another. Candidates: verification searches, the choice between quiescence and a shallow search at the last ply, the depth from which singular extensions apply, and how much history to keep between moves.

## 3. Threads

With many threads the node count grows faster than the depth, so the blend should probably follow the depth reached and the nodes of one thread, not of all. This needs tests on 4 and 8 threads.

## 4. Evaluation

The network is upstream's. Training a stronger one from scratch needs billions of positions and is out of reach for one graphics card. Two smaller questions are not:

- Does the output of the last layer deserve another scale when the search is shallow?
- Can the last layers be tuned on positions from Bobby's own short games without losing strength in long ones?

A network will ship only after it has passed the same tests as every other change.

## 5. What is left of the clock

The time plan of 0.1.0 is the largest gain so far, and there is little left to find in the same place. In replayed games [the best possible plan](docs/TIME_MANAGEMENT.md#how-much-is-left) is no better than Bobby's at one and two seconds, and hardly better than Stockfish's from five seconds on. What remains open:

- Games of a minute or more without an increment, which people play a lot. There the best plan has 8 to 19% more nodes per move than Stockfish's, and Bobby's has 2 to 6%. This rests on the assumption that time is worth the same in every move, which is only tested for games of one second.
- Time controls with periods, such as 40 moves in two minutes. Bobby leaves them to Stockfish's plan.
- When to stop a search. Bobby only changes how much time a move may take, and still stops by Stockfish's rules within that time.

## 6. Upstream

- Follow Stockfish's development branch and repeat the verification after each merge.
- Offer to upstream what holds in long searches. Fishtest can measure in a day what takes this project months.

## Known weaknesses

- The advantage is limited to small searches by design. In long analyses Bobby searches with Stockfish's values.
- All results come from one processor type and mostly from one thread.
- Values tuned in play between near-identical engines may be worth less against other opponents.
