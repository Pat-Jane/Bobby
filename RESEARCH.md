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
| [W1](research/tuning/W1.json) | What is more time worth at each stage of a game? | 20,000 nodes | 8,000 | twice the time for a move: 0.53% of a point early, 0.11% late | measured |
| [O1](research/tuning/O1.json) | Does 30% more time win what W1 says? | 1.3+0.013 against 1+0.01 in nodes | 1,200 | +58.5 ± 10.2 Elo, expected +56.9 | measured |
| [O2](research/tuning/O2.json) | What is it worth to think longer where it is hard? | 1+0.01 against fixed times in nodes | 800 | +52.5 ± 13.4 Elo | measured |
| [P1](research/experiments/P1-mini.json) | The plan by value and score against Stockfish's, 10+0.1 in miniature | 10+0.1, 100 nodes per ms | 1,372 | +23.1 ± 10.3 Elo | stopped |
| [P2](research/experiments/P2-real.json) | The plan by value and score against Stockfish's at 10+0.1 | 10+0.1 in nodes | 96 | −29.0 ± 34.1 Elo | stopped |
| [P3](research/experiments/P3-score.json) | What does the score rule add to the plan by move number? | 10+0.1, 100 nodes per ms | 788 | −23.4 ± 13.6 Elo | dropped |
| [P4](research/experiments/P4-mini.json) | The plan by move number alone against Stockfish's, 10+0.1 in miniature | 10+0.1, 100 nodes per ms | 784 | +23.5 ± 13.0 Elo | stopped |
| [M1](research/tuning/M1.json) | What makes the plan by move number better? | 10+0.1 in nodes | 892 | 1 of 18 gain, 1 lose | measured |
| [M2](research/tuning/M2.json) | When should a search stop? | 10+0.1 in nodes | 916 | 1 of 13 gain, 0 lose | measured |
| [U1](research/tuning/U1.json) | Which of upstream's latest tunes for very long games should be taken back at 1+0.01? | 1+0.01 in nodes | 1,188 | 1 of 14 gain, 1 lose | measured |
| [U2](research/tuning/U2.json) | In which direction do short searches want upstream's tunes to go? | 1+0.01 in nodes | 3,868 | 1 of 22 gain, 2 lose | measured |
| [N1](research/experiments/N1-sudden-death.json) | The plan by what time is worth against Stockfish's, at 2+0 | 2+0 in nodes | 2,000 | +8.3 ± 7.9 Elo | measured |
| [M3](research/tuning/M3.json) | Should a move get less time when the game is even or decided? | 10+0.1 in nodes | 4,000 | 1 of 8 gain, 1 lose | measured |
| [N2](research/experiments/N2-plan-1s.json) | The plan by what time is worth against the plan of Bobby 0.1.0, at 1+0.01 | 1+0.01 in nodes | 3,000 | +5.8 ± 6.7 Elo | measured |
| [E1](research/experiments/E1-learn.json) | An evaluation that learns during the game, at 20,000 nodes | 20,000 nodes | 198 | −80.4 ± 25.8 Elo | stopped |
| [C1](research/experiments/C1-prune.json) | Late quiet moves pruned by their fitted chance to refute, at 20,000 nodes | 20,000 nodes | 576 | −0.6 ± 16.9 Elo | repeated as C2 |
| [C2](research/experiments/C2-prune.json) | Late quiet moves pruned by their fitted chance to refute, with an honest bound | 20,000 nodes | 1,600 | +2.0 ± 9.7 Elo | dropped |
| [C3](research/experiments/C3-reduce.json) | Late quiet moves pruned and reduced by their fitted chance to refute | 20,000 nodes | 768 | −23.1 ± 14.5 Elo | dropped |
| [C4](research/tuning/C4.json) | In which direction should the pruning by chance move? | 20,000 nodes | 1,866 | 0 of 8 gain, 0 lose | dropped |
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

Up to move 30 Bobby spends more time than Stockfish and gains. After that it spends less and gives half of the gain back.

### What more time is worth

A time plan has to know what more time gains at each stage of the game. [`worth.py`](research/worth.py) measures it (W1). Stockfish played itself at 20,000 nodes per move, and in every pair of games a coin decided for each stage which side got more nodes there and which got fewer. After 4,000 pairs, doubling the time of a single move gains this much:

| Moves | 1–10 | 11–20 | 21–30 | 31–40 | 41–55 | From 56 |
| :-- | --: | --: | --: | --: | --: | --: |
| Gain, % of a point | 0.53 ± 0.05 | 0.51 ± 0.05 | 0.39 ± 0.05 | 0.30 ± 0.06 | 0.10 ± 0.07 | 0.11 ± 0.10 |

A game that is over by then counts as no gain, as it has to in a time plan. Twice the time for every move comes to about +127 Elo at this size of search. Two matches with [`odds.py`](research/odds.py) checked the numbers in games with a clock:

- With 30% more time Stockfish scored +58.5 ± 10.2 Elo against itself. The table predicts +56.9 (O1).
- One side used Stockfish's time management. The other got the average time for every move, whatever the position. The first scored +52.5 ± 13.4 Elo (O2). Thinking longer where it is hard is worth about as much as 30% more time.

An earlier estimate had divided the steps of the table of V1 by the differences in time and found about the same value for all moves. It mixed two things. Late in the game Bobby has less time, but it also lives on the increment, and then it cannot think longer where it is hard.

## Ideas that did not work

Kept here so that nobody has to repeat them without knowing.

**Restoring old behaviour as a block.** Seven settings that upstream had given up for the benefit of long games were switched back on for small searches. After 400 games at 12,000 nodes per move the set scored −3.5 ± 20.4 Elo. The value of a setting depends on the ones around it, and those had been retuned since. This is why the later experiments measure each change separately.

**Going back to older constants.** The table above suggests a simple source of values for short searches: the ones upstream had before it tuned for long games. [`lineage.py`](research/lineage.py) follows about 170 constants through the twelve joint tunes since January 2025, even where the code around them changed. With all twelve taken back, 200 games at 1+0.01 gave −49 ± 37 Elo. The code has been rewritten between the tunes, and its constants belong together.

**Scaling recorded clocks up.** Games of 15 seconds or a minute take long to record, so games at 5+0 were replayed at 60+0. On paper, a plan that gives every move the same share of the clock then had 15 to 30% more nodes per move than Stockfish's. In real games at 60+0 (D2) it ended with half of its minute unused and stood at −19 ± 40 Elo when the match was stopped after 56 games. A move uses 1.7 times its plan at 5+0 and 1.3 times at 15+0, because longer searches settle on a move sooner. The replay had assumed the same factor for both. Stockfish's plan makes up for this effect, and most of the flaw that the replay had found in it does not exist. The tool now contains a curve for it, fitted to 44,000 recorded moves, and predicts the clocks of games it has not seen.

**A time plan without an increment.** Bobby's plan uses the time that Stockfish sets aside for delays. In games without an increment the late moves need that time, so for a while Bobby took three quarters of Stockfish's share for each move there. Replays gave it as many nodes per move as Stockfish's plan at 5+0 and 15+0, and a few more at 60+0. In games at 15+0 it scored −15.3 ± 14.3 Elo (V8). Version 0.1.0 uses Stockfish's plan when there is no increment.

**Less time where the score is even.** [`worth.py`](research/worth.py) can also sort the moves by score. In 1,296 pairs of games (W2), more time gained next to nothing within a quarter of a pawn of zero and beyond two and a half pawns, and half a percent of a point per move in between. So a new plan gave the moves at both ends 40% of their usual time and shared the rest among the others. Against the same plan without this rule it scored −23.4 ± 13.6 Elo (P3), and weaker forms of the rule gained nothing in 2,000 pairs (M3). That a longer search gains little at a score does not mean that a shorter one costs little.

**Stopping by the share of the best move.** Stockfish knows which share of the nodes went into the best move, and lets a high one shorten the search a little. [`thinking.py`](research/thinking.py) recorded searches three times as long as usual and let a deeper search judge what each doubling had gained. A rule that relies on the share much more found the right move up to 2% more often in the same time. In games it gained nothing: −9.9 ± 11.8 Elo in 458 pairs (M2). A likely reason is that time spent on a move that does not change is not lost. The next search finds the work in the hash table.

**10+0.1 in miniature.** A game at 10+0.1 takes half a minute of computing time. With 100 nodes per millisecond instead of 1,000 it takes three seconds, and the engines still plan as for 10+0.1. Against Stockfish such games mislead. Its plan is not made for so few nodes and spends 600 ms on each of the first ten moves instead of 420. Two new plans gained 23 Elo each there (P1, P4), which says little about real games at 10+0.1. Miniatures are still useful to compare two versions of Bobby.

**Faster network updates.** A profile shows that more than 40% of the search time goes into keeping the first layer of the network up to date, most of it into adding up rows of weights. Two ideas to save some of that failed. The first was to fetch the rows from memory in another way: thirteen patterns were tried, and none was faster than the one line per row that upstream fetches. The second was a cache for the sums. A third of all changes repeats one of the last thousand, so their sums could be kept and looked up. [The patch](research/patches/change-cache.patch) plays the same moves but is 2.2% ± 1.6 slower, and other sizes and rules for what to keep were no better. The rows of a change that repeats are still close to the processor. Adding them up again costs no more than finding the sum.

**Pruning by a fitted chance.** Stockfish drops late quiet moves by four rules with limits tuned by hand. A [special build](research/patches/probe.patch) searched every move of 515,000 nodes to every depth and dropped none, so it is known which moves would have refuted their position and what the four rules would have done with them. From these records came one formula for the chance that a move refutes. At single nodes it was better than the four rules at every depth. For the same number of nodes it found 90.4 instead of 89.0% of the refutations at depth 2, and against a search three plies deeper it made about 4% fewer mistakes at depths up to five. In games it was as strong as the four rules and no stronger: +2.0 ± 9.7 Elo in 1,600 games (C2), and no change to it helped in 933 pairs (C4). Reductions by the same formula looked better still on paper and lost 23.1 ± 14.5 Elo (C3). [The patch](research/patches/chance.patch) has both. A possible reason is that the formula leans on the tables of past successes. A move with a bad record is then never searched, and its record never improves.

**The network as a move orderer.** For every position the network computes 1,024 numbers, which might also say what move to try first. To judge this fairly, sampled nodes tried their quiet moves in random order. The tables of past successes put the best move at place 4.9 on average. With the network's numbers added it came to place 4.5, at a cost of about 5% of the speed. A few simple properties of a move, such as whether it leaves or reaches an attacked square, brought it to 4.1 for almost nothing.

**An evaluation that learns during the game.** The last layer of the network is small enough to be adjusted while the engine plays. [This version](research/patches/learning-eval.patch) corrected it after each search result. On recorded positions the evaluation became more accurate. In 198 games at 20,000 nodes it lost 80.4 ± 25.8 Elo (E1). The gain on paper came from the choice of positions: where the evaluation is high and right, the search stops at once and nothing is learned, so the corrections drift to one side.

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
| `lab.py match ... --per-ms 100` | A miniature: the clock of a longer game with a tenth of the nodes. Only for versions of Bobby, see above |
| `lab.py close ID "CONCLUSION"` | End a match or a screen early, and say why |
| `lab.py resume` | Continue the queue |
| `lab.py report` | Rebuild the tables and charts of the documents and the website |
| `spsa.py screen`, `effects` | Measure many changes at once, and show what each is worth. With `--centre` each side has half of a change, in opposite directions, which measures the slope at today's values |
| `surface.py run`, `show` | Tune many directions together with a model of all games. See above for why it is no longer used |
| `spsa.py run`, `show`, `apply` | Tune parameters with SPSA, show them, write them into `src/adaptive.h` |
| `pgn.py ID` | Write the games of a match with a clock in nodes as PGN |
| `lineage.py table` | List how upstream's tunes changed each constant |
| `phases.py ID` | Let an engine judge every position of a match, to see in which part of the game each side gives ground |
| `worth.py run`, `show` | Measure what more time is worth at each stage of the game, or at each score with `--by score` |
| `odds.py run`, `show` | Give one side more time, or fixed times instead of time management |
| `thinking.py collect` | Record what the time management knows after every iteration, and what going on would have gained. Needs the engine patch in `research/patches` |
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
