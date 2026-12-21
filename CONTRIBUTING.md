# Contributing

Bug reports, experiments and patches are welcome.

## Reporting a problem

Open an issue with the output of `bobby compiler`, the UCI commands that lead to the problem, and what you expected. If the same thing happens with `Adaptive Search` off, it is probably an upstream problem. Please check with [Stockfish](https://github.com/official-stockfish/Stockfish) itself before reporting it there, and leave Bobby out of it.

"It should have played another move" is not a bug by itself. A position with a deep analysis that shows a lasting misjudgement is interesting.

## Changing the engine

1. Say what you expect and why before you test. The record of an experiment starts with its hypothesis.
2. Change one thing at a time.
3. Build it and run `python tests/bobby.py src/bobby`.
4. Play it against the version without the change: `python research/lab.py sprt YOUR-ID candidate reference`. [RESEARCH.md](RESEARCH.md) explains the tools and the bounds.
5. Send the experiment file with the patch, whatever the outcome. A change that did not work is worth knowing about.

A change to the search names the new signature in the commit message, on a line of its own: `Bench: 1234567`. A change that should not alter the search says `No functional change`.

The deep value of an adaptive parameter stays equal to upstream's. Improvements to long searches are better offered to Stockfish directly, where they can be tested on Fishtest.

## Style

C++ is formatted with `make format` (clang-format, upstream's rules). Python uses the standard library where it can and passes `python -m py_compile`.

## Licence

Bobby is distributed under the GNU GPL, version 3. By contributing you agree that your work is distributed under the same terms.
