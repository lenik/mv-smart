#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Invoked as:
#   bash scripts/install-symlinks.sh SOURCE_ROOT BUILD_ROOT PREFIX BINDIR DATADIR MANDIR
set -euo pipefail
SOURCE_ROOT="${1:-${MESON_SOURCE_ROOT:-.}}"
BUILD_ROOT="${2:-${MESON_BUILD_ROOT:-.}}"
prefix="${3:-/usr/local}"
bindir="${4:-$prefix/bin}"
datadir="${5:-$prefix/share}"
mandir="${6:-$prefix/share/man}"
mkdir -p "$bindir" "$datadir/mv-smart/backends" "$datadir/bash-completion/completions" "$mandir/man1"
sudo ln -sfn "${BUILD_ROOT}/mv-smart" "$bindir/mv-smart"
sudo ln -sfn "${BUILD_ROOT}/runtime.py" "$datadir/mv-smart/runtime.py"
sudo ln -sfn "${BUILD_ROOT}/paths.py" "$datadir/mv-smart/paths.py"
sudo ln -sfn "${BUILD_ROOT}/VERSION" "$datadir/mv-smart/VERSION"
sudo ln -sfn "${SOURCE_ROOT}/src/backends" "$datadir/mv-smart/backends"
sudo ln -sfn "${BUILD_ROOT}/mv-smart.1" "$mandir/man1/mv-smart.1"
sudo ln -sfn "${SOURCE_ROOT}/mv-smart.bash" "$datadir/bash-completion/completions/mv-smart"
printf "Symlinks installed under %s\n" "$prefix"
