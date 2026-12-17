# Copyright (C) 2026 Lenik <mv-smart@bodz.net>
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Path helpers mirroring GNU mv destination rules."""

from __future__ import annotations

import hashlib
import os
import re
from pathlib import Path


def abspath(path: str | os.PathLike[str]) -> Path:
    return Path(os.path.abspath(os.path.expanduser(str(path))))


def cursor_workspace_id(path: Path | str, *, ino: int | None = None) -> str:
    """Cursor single-folder workspaceStorage id.

    Empirically (Cursor linux build): ``md5(fsPath + String(ino))``.
    ``ino`` defaults to the live inode of ``path`` (``mv`` preserves it).
    """
    p = abspath(path)
    if ino is None:
        ino = p.stat().st_ino
    h = hashlib.md5()
    h.update(str(p).encode("utf-8"))
    h.update(str(ino).encode("utf-8"))
    return h.hexdigest()


def cursor_project_slug(path: Path | str) -> str:
    """Map an absolute folder path to Cursor's `.cursor/projects/<slug>` name.

    Observed rule: strip leading `/`, then replace runs of `/`, `_`, or
    whitespace with a single `-`. Case is preserved.
    """
    p = abspath(path)
    s = str(p).lstrip("/")
    return re.sub(r"[/_\s]+", "-", s)


def file_uri(path: Path | str) -> str:
    """Build a `file://` URI with spaces percent-encoded (VS Code style)."""
    from urllib.parse import quote

    p = abspath(path)
    return "file://" + quote(str(p), safe="/")


def uri_to_path(uri: str) -> Path | None:
    from urllib.parse import unquote

    if not isinstance(uri, str) or not uri.startswith("file://"):
        return None
    return Path(unquote(uri[len("file://") :]))


def resolve_moves(
    sources: list[str],
    dest: str,
    *,
    target_directory: bool = False,
) -> list[tuple[Path, Path]]:
    """Return `(src, final_dest)` pairs using GNU-mv-like rules."""
    srcs = [abspath(s) for s in sources]
    dst = abspath(dest)

    if not srcs:
        raise SystemExit("mv-smart: missing file operand")

    multi = len(srcs) > 1 or target_directory
    if multi or dst.is_dir() or str(dest).endswith(os.sep):
        if not target_directory and not dst.is_dir() and not str(dest).endswith(os.sep):
            # multiple sources require dest to be an existing directory
            if len(srcs) > 1 and not dst.is_dir():
                raise SystemExit(f"mv-smart: target '{dest}' is not a directory")
        if not dst.exists() and (target_directory or str(dest).endswith(os.sep) or len(srcs) > 1):
            # dry-run friendly: still compute dest_dir/basename
            pass
        pairs = []
        for src in srcs:
            pairs.append((src, dst / src.name))
        return pairs

    # single rename/move onto dest path
    return [(srcs[0], dst)]


def paths_equal(a: Path | str, b: Path | str) -> bool:
    return abspath(a) == abspath(b)
