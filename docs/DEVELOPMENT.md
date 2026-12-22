# Development notes

## Where Bobby differs from Stockfish

Bobby's changes are kept small and in few places, so that upstream can be merged often.

| File | Change |
| :-- | :-- |
| `src/adaptive.h` | New. The table of parameters, the blend for the search and the constants of time management |
| `src/search.cpp`, `src/search.h` | Constants replaced by `ap.name`; `ap.blend(...)` at the start of each iteration; `tm.finish(...)` at the end of a search |
| `src/timeman.cpp`, `src/timeman.h` | The measured lag, the least horizon, the reserve and the factor for short plans |
| `src/engine.cpp` | The option `Adaptive Search` |
| `src/tune.cpp` | Registers the parameters as options in tuning builds |
| `src/misc.cpp`, `src/uci.cpp`, `src/types.h` | Name, version, authors, help text |
| `src/Makefile`, `src/bobby.rc`, `src/bobby.ico` | Name of the executable, icon and version details on Windows |

`git diff 358d1948 -- src` shows all of it.

## The rule that keeps merges safe

The deep value of every parameter is upstream's constant. With `Adaptive Search` off, the bench signature must be the one that upstream published for the commit Bobby is based on. `tests/bobby.py` holds that number as `UPSTREAM_BENCH`. `UPSTREAM_CLOCK` does the same for time management, which the bench does not reach.

## Merging a newer Stockfish

1. `git fetch upstream` and `git merge` the commit you want. Take `upstream` as a read-only remote: this repository never pushes to it.
2. Where a merge conflict touches a constant that is adaptive, put upstream's new constant into the deep column of `src/adaptive.h`. If upstream removed the term, remove the parameter.
3. Set `UPSTREAM_BENCH` in `tests/bobby.py` to the signature in upstream's commit message, and `upstream` in `src/misc.cpp` to the new base. If upstream changed time management, get the new `UPSTREAM_CLOCK` by calling `clock_signature()` with an upstream build.
4. Build and run `python tests/bobby.py src/bobby`. The tests `adaptive_off_is_upstream` and `clock_off_is_upstream` fail if something was missed.
5. Retest the shallow values. They were tuned around the old deep ones.

## Releasing

1. Set `version` in `src/misc.cpp`, and update `CHANGELOG.md`, `docs/releases/VERSION.md`, the changelog section and the version in `site/index.html`, and the version in `site/install.ps1` and `site/install.sh`.
2. `python research/lab.py report` refreshes every table and chart.
3. Commit with a `Bench:` line, wait for the CI, then push the tag `vVERSION`. The release workflow builds nine targets, checks each one against the bench, runs the tests and publishes the archives with their checksums and the source.

## Reproducing the artwork

```sh
python tools/brand/logo.py                                 # logo, marks, favicon, Windows icon, and the mark for Stockfish
python tools/brand/knight_model.py site/assets/knight.bin  # the knight as a cloud of points
python tools/brand/cod_model.py site/assets/cod.bin        # the cod that stands for Stockfish
python tools/brand/render.py                               # banner, GIF, social preview, release image
python tools/site/record_analysis.py src/bobby site/data/analysis.json
python tools/site/export_games.py                          # every game against Stockfish, from work/pgn
```

They need numpy and Pillow, and Node for the renderer that the website uses too.
