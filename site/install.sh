#!/bin/sh
# Installs the Bobby chess engine for the current user.
#
#   curl -fsSL https://__OWNER_LC__.github.io/Bobby/install.sh | sh
#
# Picks the build for this processor, checks its SHA-256 against the published list, and runs the
# engine once. Needs no root. Files go to ~/.local/share/bobby, with a link in ~/.local/bin.
# Source: https://github.com/__OWNER__/Bobby/blob/main/site/install.sh
set -eu

main() {
    version=0.1.0
    base=${BOBBY_BASE_URL:-https://github.com/__OWNER__/Bobby/releases/download/v$version}
    dir=${BOBBY_HOME:-$HOME/.local/share/bobby}
    bin=${BOBBY_BIN:-$HOME/.local/bin}

    case "$(uname -s)-$(uname -m)" in
        Linux-x86_64 | Linux-amd64)
            builds="linux-x86-64"
            has avx2 bmi2 popcnt && builds="linux-x86-64-avx2 $builds"
            has avx512f avx512bw avx512vl avx512_vnni avx512_vbmi2 avx512_bitalg avx512_vpopcntdq avx512ifma &&
                builds="linux-x86-64-avx512icl $builds"
            ;;
        Linux-aarch64 | Linux-arm64)
            builds="linux-arm64"
            has asimddp && builds="linux-arm64-dotprod $builds"
            ;;
        Darwin-arm64) builds="macos-apple-silicon" ;;
        Darwin-*) die "There is no build for Intel Macs yet. See docs/BUILDING.md in the repository to compile one." ;;
        *) die "There is no build for $(uname -s) on $(uname -m). See docs/BUILDING.md in the repository to compile one." ;;
    esac

    tmp=$(mktemp -d)
    trap 'rm -rf "$tmp"' EXIT
    fetch "$base/SHA256SUMS" "$tmp/SHA256SUMS"

    for build in $builds; do
        name="bobby-$version-$build"
        echo "Downloading $name"
        fetch "$base/$name.tar.gz" "$tmp/$name.tar.gz"
        want=$(awk -v f="$name.tar.gz" '$2 == f || $2 == "*" f { print $1 }' "$tmp/SHA256SUMS")
        [ -n "$want" ] || die "No published checksum for $name.tar.gz."
        [ "$(sha256 "$tmp/$name.tar.gz")" = "$want" ] || die "The checksum of $name.tar.gz is wrong. Nothing was installed."
        tar -xzf "$tmp/$name.tar.gz" -C "$tmp"
        if ! echo compiler | "$tmp/$name/bobby" 2>/dev/null | grep -q Bobby; then
            echo "This build does not run on your processor. Trying the next one."
            continue
        fi
        mkdir -p "$dir" "$bin"
        mv -f "$tmp/$name"/* "$dir/" # unlike cp, this works while an older Bobby is running
        ln -sf "$dir/bobby" "$bin/bobby"
        echo
        echo "Bobby $version is installed. Add this file to your chess interface as a UCI engine:"
        echo "  $dir/bobby"
        return
    done
    die "No build runs on this processor. See docs/BUILDING.md in the repository to compile one."
}

die() {
    echo "$1" >&2
    exit 1
}

# True if the processor reports every feature named
has() {
    features=" $(grep -m 1 -E '^(flags|Features)' /proc/cpuinfo | cut -d : -f 2) "
    for f in "$@"; do
        case "$features" in *" $f "*) ;; *) return 1 ;; esac
    done
}

fetch() {
    if command -v curl >/dev/null 2>&1; then
        curl -fsSL -o "$2" "$1"
    elif command -v wget >/dev/null 2>&1; then
        wget -qO "$2" "$1"
    else
        die "curl or wget is needed."
    fi || die "Could not download $1"
}

sha256() {
    if command -v sha256sum >/dev/null 2>&1; then sha256sum "$1"; else shasum -a 256 "$1"; fi | cut -d ' ' -f 1
}

main
