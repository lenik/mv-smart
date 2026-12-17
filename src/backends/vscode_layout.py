# Copyright (C) 2026 Lenik <mv-smart@bodz.net>
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Shared helpers for VS Code–family apps (Cursor, Windsurf, Devin)."""

from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path
from typing import Any, Callable
from urllib.parse import quote, unquote

from paths import abspath, file_uri, paths_equal, uri_to_path


def rewrite_uri_string(value: str, src: Path, dst: Path) -> tuple[str, bool]:
    if not isinstance(value, str):
        return value, False
    src_s = str(abspath(src))
    dst_s = str(abspath(dst))

    if value.startswith("file://"):
        old = unquote(value[len("file://") :])
        if paths_equal(old, src_s):
            return file_uri(dst_s), True
        return value, False

    if paths_equal(value, src_s):
        return dst_s, True
    return value, False


def rewrite_uri_obj(uri: dict[str, Any], src: Path, dst: Path) -> bool:
    if not isinstance(uri, dict):
        return False
    changed = False
    src_s = str(abspath(src))
    dst_s = str(abspath(dst))
    for key in ("fsPath", "path"):
        if key in uri and isinstance(uri[key], str) and paths_equal(uri[key], src_s):
            uri[key] = dst_s
            changed = True
    if "external" in uri and isinstance(uri["external"], str):
        new, ch = rewrite_uri_string(uri["external"], src, dst)
        if ch:
            uri["external"] = new
            changed = True
    return changed


def deep_rewrite_json(obj: Any, src: Path, dst: Path) -> tuple[Any, int]:
    """Rewrite folder URI strings / URI-keyed dicts. Returns (obj, change_count)."""
    changes = 0

    if isinstance(obj, dict):
        # Rewrite URI-like keys first (profileAssociations.workspaces)
        for k in list(obj.keys()):
            nk, ch = rewrite_uri_string(k, src, dst) if isinstance(k, str) else (k, False)
            if ch:
                obj[nk] = obj.pop(k)
                changes += 1
                k = nk
            child, n = deep_rewrite_json(obj[k], src, dst)
            obj[k] = child
            changes += n
        return obj, changes

    if isinstance(obj, list):
        out = []
        for item in obj:
            child, n = deep_rewrite_json(item, src, dst)
            out.append(child)
            changes += n
        return out, changes

    if isinstance(obj, str):
        nv, ch = rewrite_uri_string(obj, src, dst)
        return nv, (1 if ch else 0)

    return obj, 0


def find_workspace_storage_ids(ws_root: Path, src: Path) -> list[tuple[str, Path]]:
    """Return `(workspace_id, workspace.json path)` whose folder matches `src`."""
    hits: list[tuple[str, Path]] = []
    if not ws_root.is_dir():
        return hits
    for entry in ws_root.iterdir():
        wj = entry / "workspace.json"
        if not wj.is_file():
            continue
        try:
            data = json.loads(wj.read_text())
        except (OSError, json.JSONDecodeError):
            continue
        folder = data.get("folder")
        path = uri_to_path(folder) if isinstance(folder, str) else None
        if path is not None and paths_equal(path, src):
            hits.append((entry.name, wj))
    return hits


def update_workspace_json(wj: Path, dst: Path, *, dry_run: bool) -> str:
    data = json.loads(wj.read_text())
    new_uri = file_uri(dst)
    old = data.get("folder")
    if old == new_uri:
        return f"workspace.json already points at {dst}"
    action = f"workspace.json {wj.parent.name}: {old} -> {new_uri}"
    if not dry_run:
        data["folder"] = new_uri
        wj.write_text(json.dumps(data, indent=2) + "\n")
    return action


def update_storage_json(storage_path: Path, src: Path, dst: Path, *, dry_run: bool) -> list[str]:
    actions: list[str] = []
    if not storage_path.is_file():
        return actions
    data = json.loads(storage_path.read_text())
    data, n = deep_rewrite_json(data, src, dst)
    if n:
        actions.append(f"{storage_path.name}: rewrote {n} path ref(s)")
        if not dry_run:
            storage_path.write_text(json.dumps(data, indent=2) + "\n")
    return actions


def update_item_table_json(
    db_path: Path,
    key: str,
    mutator: Callable[[Any], tuple[Any, list[str]]],
    *,
    dry_run: bool,
) -> list[str]:
    """Load JSON from ItemTable[key], mutate, write back."""
    if not db_path.is_file():
        return []
    con = sqlite3.connect(str(db_path), timeout=60)
    try:
        cur = con.cursor()
        cur.execute("select value from ItemTable where key=?", (key,))
        row = cur.fetchone()
        if not row:
            return []
        val = row[0]
        if isinstance(val, bytes):
            val = val.decode("utf-8", "replace")
        data = json.loads(val)
        new_data, actions = mutator(data)
        if actions and not dry_run:
            cur.execute(
                "update ItemTable set value=? where key=?",
                (json.dumps(new_data, separators=(",", ":")), key),
            )
            con.commit()
        return actions
    finally:
        con.close()


def home() -> Path:
    return Path(os.path.expanduser("~"))
