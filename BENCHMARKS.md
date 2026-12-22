# Benchmarks

Bobby is measured against the Stockfish development version it is built on, and against the latest Stockfish release. Every number on this page is generated from the match records in [`research/experiments`](research/experiments) by `python research/lab.py report`. The games themselves are attached to the [release](https://github.com/__OWNER__/Bobby/releases).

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

"In nodes" means that the clock counted nodes instead of milliseconds, as explained [below](#conditions). *Likelihood of superiority* is the probability that the engine which scored more is really the stronger one, given only that match. An interval that contains zero means the match did not settle the question.

## Speed

<!-- speed:start -->
| Engine | Nodes per second, median | Difference |
| :-- | --: | --: |
| Bobby | 1.38 million | +2.5% ± 5.2 |
| Stockfish 19 | 1.23 million | −9.5% ± 4.0 |
| Stockfish dev | 1.35 million | reference |
<!-- speed:end -->

Measured on one thread, in processor time and not in real time, so that other programs have little influence. Every engine searches 100,000 nodes from each position of the built-in bench, and the runs alternate between the engines. More nodes per second do not by themselves mean more strength, but fewer would have to be paid for.

## Conditions

| | |
| :-- | :-- |
| Processor | AMD Ryzen 7 7800X3D, 8 cores, one engine thread per core |
| System | Windows 10 |
| Compiler | the same Clang version and flags for every engine, with profile-guided and link-time optimisation |
| Architecture | `x86-64-avx512icl` for every engine |
| Hash | 16 MB per engine unless stated |
| Tablebases, pondering, own books | none, for every engine |
| Match runner | [`research/lab.py`](research/lab.py) for a clock in nodes, [Fastchess](https://github.com/Disservin/fastchess) 1.8.3 for a real one |
| End of a game | The rules of chess, and Fishtest's adjudication: a side resigns after three of its moves at −6.00 or worse; a draw is called after move 34 once both sides have stayed within ±0.20 for eight moves |

**The clock in nodes.** The test machine is somebody's desktop and is used during the matches. A real clock would hand the time that other programs take to one engine or the other at random. Most matches therefore use a feature of Stockfish, the option `nodestime`: both engines get 1,000 nodes for every millisecond of the time control and manage them like time. A game then depends on nothing but the two engines. What such a clock leaves out is the difference in speed, which is measured [above](#speed), and the delays of a real one. A match with a real clock checks both.

It leaves out one more thing. Stockfish takes less time for a move when it has less on the clock than its opponent, but with `nodestime` an engine knows only its own nodes. Where this could change the result, in games without an increment, both engines are built with [a patch of two lines](research/patches/both-clocks.patch) that tells them both clocks.

**Several threads.** With more than one thread, a clock in nodes runs on for the others while one of them waits for a core, so these matches need free cores after all. The first one here had too few. It asked for eight threads on a computer in use, and under those conditions 5 to 10% of all searches with a limit of 20 ms took more than 40. It was stopped at −20.5 ± 22.7 Elo after 288 of 400 games ([record](research/experiments/V4-threads.json)). The table shows the repeat with half as many games at once, new openings and a length of 1,000 games, set before it began.

**The engine that played.** Bobby had a time plan for games without an increment until a match at 15+0 (V8). It scored −15.3 ± 14.3 Elo with it ([record](research/experiments/V8-no-increment.json)), and the plan was removed. That match is not in the table, because it did not measure the released engine. The one at 15+0 in the table is its repeat, with new openings. All matches with an increment except the one at 10+0.1 were played before the removal, which does not concern them. A hundred games of each match that can be repeated exactly were played again with the final engine, and every move was the same. The records name the exact source and checksum of each build.

**Openings.** Matches start from positions of the [Stockfish project's opening books](https://github.com/official-stockfish/books). The large UHO Lichess book is shuffled once with a fixed seed and split into two parts that share no line: 600,000 positions for screening and tuning, and 300,000 that are used only for the verification matches above. Every position is played twice with colours reversed. Such openings favour White on purpose, which lowers the number of draws; playing both colours cancels the advantage. The Chess960 match starts from the 960 starting positions themselves, 200 of them.

**Statistics.** The two games from one opening are not independent, so the pair is the unit of every calculation. Elo differences come from the mean pair score and the intervals from the spread of the five possible pair results, the same pentanomial model Fishtest uses. Matches have a fixed length that is set before they start. Sequential tests (SPRT) are used during development, with error rates of 5%, and are never reported as an estimate of strength.

**Load.** Matches with a real clock run at reduced priority, and the runner measures before every batch how many cores other programs are using and leaves those and one more alone.

## What the numbers do not say

- They describe one processor, one operating system and short to medium time controls. A result at one second per game says nothing about a game of two hours.
- Bobby inherits what Stockfish has gained since version 19. That part of its lead over Stockfish 19 is Stockfish's work. The matches against the development version show what Bobby adds.
- In long searches Bobby uses its upstream version's values by design, so its advantage has to vanish as the time control grows.
- Differences between engines that share nearly all of their code are not comparable with those in rating lists made of many unrelated engines.

## Repeating a match

```sh
python research/lab.py build sf-dev --ref 358d1948
python research/lab.py build bobby
python research/lab.py match MY-1 bobby sf-dev --tc 1+0.01 --node-clock --games 3000 --book holdout
```

Without `--node-clock` the match uses a real clock and Fastchess.

The tools need the toolchain, Fastchess and the books below `work/`. [RESEARCH.md](RESEARCH.md#setting-up) says where they come from.
