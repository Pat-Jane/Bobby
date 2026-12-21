# Installing Bobby

Bobby is a chess engine without a board of its own. It runs inside a chess interface that speaks UCI, such as [En Croissant](https://encroissant.org), [Cute Chess](https://cutechess.com), [Nibbler](https://github.com/rooklift/nibbler), Arena, BanksiaGUI or ChessBase.

## With one command

Windows, in PowerShell:

```powershell
irm https://__OWNER_LC__.github.io/Bobby/install.ps1 | iex
```

Linux and macOS:

```sh
curl -fsSL https://__OWNER_LC__.github.io/Bobby/install.sh | sh
```

The script looks at your processor, downloads the matching build from the GitHub release, compares its SHA-256 checksum with the published one, and starts the engine once to see that it runs. It prints the path to give to your chess interface. It needs no administrator rights and changes nothing outside its own folder:

| System | Folder |
| :-- | :-- |
| Windows | `%LOCALAPPDATA%\Programs\Bobby` |
| Linux, macOS | `~/.local/share/bobby`, with a link in `~/.local/bin` |

To remove Bobby, delete that folder and the link.

## By hand

Download an archive from the [releases page](https://github.com/__OWNER__/Bobby/releases), unpack it anywhere, and add the executable to your chess interface as a UCI engine.

| Archive | Needs |
| :-- | :-- |
| `windows-x86-64-avx512icl`, `linux-x86-64-avx512icl` | AMD Zen 4 or newer, Intel Ice Lake or newer |
| `windows-x86-64-avx2`, `linux-x86-64-avx2` | AVX2: Intel from 2013, AMD from 2015 |
| `windows-x86-64`, `linux-x86-64` | any 64-bit Intel or AMD processor |
| `linux-arm64-dotprod` | ARMv8.2 with dot product: Raspberry Pi 5, most ARM servers |
| `linux-arm64` | any 64-bit ARM processor |
| `macos-apple-silicon` | Apple M1 or newer |

A build for a newer processor than yours stops at once with an illegal instruction. Take the next one down.

To check a download, compare it with `SHA256SUMS` from the same release:

```powershell
Get-FileHash bobby-0.1.0-windows-x86-64-avx2.zip
```

```sh
sha256sum --ignore-missing -c SHA256SUMS
```

The programs are not signed. Windows SmartScreen and macOS Gatekeeper may ask before the first start.

## Settings worth knowing

| Option | Default | Meaning |
| :-- | --: | :-- |
| `Threads` | 1 | Processor threads to use. One per physical core is a good start |
| `Hash` | 16 | Memory for the hash table, in megabytes. Give long analyses a few thousand |
| `SyzygyPath` | empty | Folder with Syzygy endgame tablebases |
| `Adaptive Search` | on | Bobby's time plan for short games and its values for small searches. Off gives exactly the Stockfish version Bobby is based on |
| `MultiPV` | 1 | Number of lines to analyse at once |

All other options work as in Stockfish and are described in the [Stockfish documentation](https://official-stockfish.github.io/docs/stockfish-wiki/UCI-&-Commands.html).
