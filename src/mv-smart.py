#!/usr/bin/env python3
# Copyright (C) 2026 Lenik <mv-smart@bodz.net>
# SPDX-License-Identifier: AGPL-3.0-or-later

"""mv-smart: move paths and rewrite IDE/agent session references."""

from __future__ import annotations

import argparse
import os
import shutil
import sys
from pathlib import Path
from typing import TextIO


def _is_libdir(path: Path) -> bool:
    return (path / "runtime.py").is_file() and (
        path / "backends" / "__init__.py"
    ).is_file()


def _add_libdir() -> None:
    """Put helper modules on sys.path for builddir and prefix installs.

    Require ``backends/`` as well as ``runtime.py``: other packages also
    install a generic ``runtime.py`` into bindir (identicon), so a lone
    ``runtime.py`` is not enough to identify this program's modules.
    """
    here = Path(__file__).resolve().parent
    candidates: list[Path] = []
    env = os.environ.get("MV_SMART_LIBDIR")
    if env:
        candidates.append(Path(env))
    # Prefix layout first: $prefix/bin/mv-smart + $prefix/share/mv-smart/
    candidates.append(here.parent / "share" / "mv-smart")
    candidates.append(here)
    for cand in candidates:
        if _is_libdir(cand):
            path = str(cand)
            if path not in sys.path:
                sys.path.insert(0, path)
            return


_add_libdir()

from backends import list_backend_names, load_backends
from runtime import init_i18n, program_version
from paths import abspath, resolve_moves


def usage(out: TextIO) -> None:
    names = ", ".join(list_backend_names())
    out.write(
        _(
            "Usage: mv-smart [OPTION]... SOURCE... DEST\n"
            "   or: mv-smart [OPTION]... -t DIRECTORY SOURCE...\n"
            "   or: mv-smart [OPTION]... --detect-only SOURCE...\n"
            "Move SOURCE to DEST like mv(1), then rewrite IDE/agent session\n"
            "bindings so chats stay attached (Cursor/Grok Build, Windsurf, Devin).\n"
        )
    )
    out.write("\n")
    out.write(_("Options:\n"))
    out.write("  -t, --target-directory DIR  ")
    out.write(_("move all sources into DIR\n"))
    out.write("  -n, --dry-run               ")
    out.write(_("print actions; do not move or write\n"))
    out.write("  -f, --force                 ")
    out.write(_("overwrite an existing destination\n"))
    out.write("  -v, --verbose               ")
    out.write(_("repeat for more verbose loggings\n"))
    out.write("  -q, --quiet                 ")
    out.write(_("show less logging messages\n"))
    out.write("      --backends=LIST         ")
    out.write(_("enable only these backends (comma-separated)\n"))
    out.write("      --no-cursor             ")
    out.write(_("skip Cursor / Grok Build\n"))
    out.write("      --no-windsurf           ")
    out.write(_("skip Windsurf\n"))
    out.write("      --no-devin              ")
    out.write(_("skip Devin\n"))
    out.write("      --detect-only           ")
    out.write(_("scan for sessions; do not move\n"))
    out.write("  -h, --help                  ")
    out.write(_("display this help and exit\n"))
    out.write("      --version               ")
    out.write(_("output version information and exit\n"))
    out.write("\n")
    out.write(_("Backends: {names}\n").format(names=names))
    out.write("\n")
    out.write(_("Report bugs to: <{email}>\n").format(email="mv-smart@bodz.net"))


def version(out: TextIO) -> None:
    out.write(f"mv-smart {program_version()}\n")
    out.write(_("Copyright (C) {year} {author}\n").format(year=2026, author="Lenik"))
    out.write(_("License AGPL-3.0-or-later: <https://www.gnu.org/licenses/agpl-3.0.html>\n"))
    out.write(_("This is free software: you are free to change and redistribute it.\n"))
    out.write(_("This project opposes AI exploitation and AI hegemony.\n"))
    out.write(
        _(
            "This project rejects mindless MIT-style licensing and politically naive "
            "BSD-style licensing.\n"
        )
    )
    out.write(_("There is NO WARRANTY, to the extent permitted by law.\n"))


def build_parser() -> argparse.ArgumentParser:
    names = ", ".join(list_backend_names())
    p = argparse.ArgumentParser(
        prog="mv-smart",
        add_help=False,
        description=_(
            "Move files/directories like mv, then rewrite IDE/agent session "
            "references (Cursor/Grok Build, Windsurf, Devin, …)."
        ),
    )
    p.add_argument("paths", nargs="*")
    p.add_argument("-t", "--target-directory", metavar="DIR")
    p.add_argument("-n", "--dry-run", action="store_true")
    p.add_argument("-v", "--verbose", action="count", default=0)
    p.add_argument("-q", "--quiet", action="store_true")
    p.add_argument("-f", "--force", action="store_true")
    p.add_argument("--backends", metavar="LIST")
    p.add_argument("--no-cursor", action="store_true")
    p.add_argument("--no-windsurf", action="store_true")
    p.add_argument("--no-devin", action="store_true")
    p.add_argument("--detect-only", action="store_true")
    p.add_argument("-h", "--help", action="store_true")
    p.add_argument("--version", action="store_true")
    # Keep names visible for epilog consumers / tests.
    p.set_defaults(_backend_names=names)
    return p


def _log(msg: str, *, quiet: bool = False) -> None:
    if quiet:
        return
    print(msg)


def _err(msg: str) -> None:
    print(msg, file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    init_i18n(sys.argv[0] if sys.argv else "mv-smart")
    args_list = list(sys.argv[1:] if argv is None else argv)

    parser = build_parser()
    args = parser.parse_args(args_list)

    if args.help:
        usage(sys.stdout)
        return 0
    if args.version:
        version(sys.stdout)
        return 0

    if not args.paths:
        _err(_("mv-smart: missing file operand"))
        _err(_("Try 'mv-smart --help' for more information."))
        return 2

    disabled: set[str] = set()
    if args.no_cursor:
        disabled.add("cursor")
    if args.no_windsurf:
        disabled.add("windsurf")
    if args.no_devin:
        disabled.add("devin")

    enabled: set[str] | None = None
    if args.backends:
        enabled = {x.strip() for x in args.backends.split(",") if x.strip()}
        unknown = enabled - set(list_backend_names())
        if unknown:
            _err(
                _("mv-smart: unknown backend(s): {names}").format(
                    names=", ".join(sorted(unknown))
                )
            )
            return 2

    backends = load_backends(enabled=enabled, disabled=disabled)
    if not backends:
        _err(_("mv-smart: no backends enabled"))
        return 2

    quiet = args.quiet
    verbose = args.verbose

    if args.detect_only:
        if args.target_directory:
            _err(_("mv-smart: --detect-only does not take -t/--target-directory"))
            return 2
        pairs = [(abspath(s), abspath(s)) for s in args.paths]
    elif args.target_directory:
        try:
            pairs = resolve_moves(args.paths, args.target_directory, target_directory=True)
        except SystemExit as e:
            _err(str(e))
            return 2
    else:
        if len(args.paths) < 2:
            _err(_("mv-smart: missing destination operand"))
            return 2
        try:
            pairs = resolve_moves(args.paths[:-1], args.paths[-1], target_directory=False)
        except SystemExit as e:
            _err(str(e))
            return 2

    for src, _dst in pairs:
        if not src.exists():
            _err(
                _("mv-smart: cannot stat '{path}': No such file or directory").format(
                    path=src
                )
            )
            return 1

    for src, dst in pairs:
        if args.detect_only:
            _log(f"== {src}", quiet=quiet)
        else:
            _log(f"== {src} -> {dst}", quiet=quiet)
        for backend in backends:
            findings = backend.detect(src)
            if not findings:
                if verbose:
                    _log(f"  [{backend.name}] (none)", quiet=quiet)
                continue
            for f in findings:
                _log(f"  [{backend.name}] {f.kind}: {f.detail}", quiet=quiet)

    if args.detect_only:
        return 0

    overall_rc = 0
    for src, dst in pairs:
        if src.resolve() == dst.resolve():
            _log(f"skip (same path): {src}", quiet=quiet)
            continue

        if dst.exists() and not args.force:
            _err(
                _("mv-smart: destination exists: {path} (use -f to overwrite)").format(
                    path=dst
                )
            )
            overall_rc = 1
            continue

        if args.dry_run:
            _log(f"DRY-RUN mv {src} -> {dst}", quiet=quiet)
        else:
            try:
                dst.parent.mkdir(parents=True, exist_ok=True)
                if dst.exists() and args.force:
                    if dst.is_dir() and not dst.is_symlink():
                        shutil.rmtree(dst)
                    else:
                        dst.unlink()
                shutil.move(str(src), str(dst))
                _log(f"moved {src} -> {dst}", quiet=quiet)
            except OSError as e:
                _err(
                    _("mv-smart: failed to move {src} -> {dst}: {err}").format(
                        src=src, dst=dst, err=e
                    )
                )
                overall_rc = 1
                continue

        for backend in backends:
            result = backend.migrate(src, dst, dry_run=args.dry_run)
            prefix = "DRY-RUN " if args.dry_run else ""
            for action in result.actions:
                if action.startswith("(no ") and not verbose:
                    continue
                _log(f"  [{backend.name}] {prefix}{action}", quiet=quiet)
            for err in result.errors:
                _err(f"  [{backend.name}] ERROR: {err}")
                overall_rc = 1

    return overall_rc


if __name__ == "__main__":
    raise SystemExit(main())
