# Copyright (C) 2026 Lenik <mv-smart@bodz.net>
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Cursor / Grok Build session migration.

Grok Build uses the same on-disk layout as Cursor:
  ~/.cursor/projects/<slug>/
  ~/.config/Cursor/User/workspaceStorage/<id>/workspace.json
  ~/.config/Cursor/User/globalStorage/storage.json
  ~/.config/Cursor/User/globalStorage/state.vscdb
    - glass.localAgentProjects.v1
    - workspaceMetadata.entries
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

from backends.base import Finding, MigrateResult
from backends import vscode_layout as vsc
from paths import abspath, cursor_project_slug, file_uri, paths_equal


class CursorBackend:
    name = "cursor"
    description = "Cursor / Grok Build agent sessions & workspace bindings"

    def __init__(self, cursor_home: Path | None = None, config_home: Path | None = None):
        home = vsc.home()
        self.projects_root = (cursor_home or home / ".cursor") / "projects"
        self.user_root = (config_home or home / ".config" / "Cursor") / "User"
        self.ws_root = self.user_root / "workspaceStorage"
        self.storage_json = self.user_root / "globalStorage" / "storage.json"
        self.state_db = self.user_root / "globalStorage" / "state.vscdb"

    def _project_dir(self, path: Path) -> Path:
        return self.projects_root / cursor_project_slug(path)

    def detect(self, src: Path) -> list[Finding]:
        src = abspath(src)
        findings: list[Finding] = []

        proj = self._project_dir(src)
        if proj.is_dir():
            transcripts = proj / "agent-transcripts"
            n = 0
            if transcripts.is_dir():
                n = sum(1 for _ in transcripts.glob("*/*.jsonl"))
            detail = f"project {proj.name}"
            if n:
                detail += f" ({n} transcript(s))"
            findings.append(Finding(kind="cursor-project", detail=detail, path=proj))

        for wid, wj in vsc.find_workspace_storage_ids(self.ws_root, src):
            findings.append(
                Finding(kind="cursor-workspace", detail=f"workspaceStorage/{wid}", path=wj)
            )

        for name in self._glass_names_for(src):
            findings.append(Finding(kind="cursor-glass", detail=f"glass project: {name}"))

        return findings

    def _glass_names_for(self, src: Path) -> list[str]:
        if not self.state_db.is_file():
            return []
        import sqlite3

        con = sqlite3.connect(f"file:{self.state_db}?mode=ro", uri=True)
        try:
            cur = con.cursor()
            cur.execute(
                "select value from ItemTable where key=?",
                ("glass.localAgentProjects.v1",),
            )
            row = cur.fetchone()
            if not row:
                return []
            val = row[0]
            if isinstance(val, bytes):
                val = val.decode("utf-8", "replace")
            projects = json.loads(val)
            names = []
            for p in projects:
                uri = (p.get("workspace") or {}).get("uri") or {}
                path = uri.get("fsPath") or uri.get("path")
                if path and paths_equal(path, src):
                    names.append(p.get("name") or "(unnamed)")
            return names
        except (OSError, json.JSONDecodeError, sqlite3.Error):
            return []
        finally:
            con.close()

    def migrate(self, src: Path, dst: Path, *, dry_run: bool = False) -> MigrateResult:
        src, dst = abspath(src), abspath(dst)
        result = MigrateResult(backend=self.name)

        # 1) rename ~/.cursor/projects/<slug>
        old_proj = self._project_dir(src)
        new_proj = self._project_dir(dst)
        if old_proj.is_dir():
            if new_proj.exists() and not paths_equal(old_proj, new_proj):
                result.errors.append(
                    f"refusing to overwrite existing project dir: {new_proj}"
                )
            elif paths_equal(old_proj, new_proj):
                result.actions.append(f"project slug unchanged: {old_proj.name}")
            else:
                result.actions.append(f"rename project {old_proj.name} -> {new_proj.name}")
                if not dry_run:
                    new_proj.parent.mkdir(parents=True, exist_ok=True)
                    shutil.move(str(old_proj), str(new_proj))

        # 2) workspaceStorage workspace.json
        for wid, wj in vsc.find_workspace_storage_ids(self.ws_root, src):
            try:
                result.actions.append(vsc.update_workspace_json(wj, dst, dry_run=dry_run))
            except (OSError, json.JSONDecodeError) as e:
                result.errors.append(f"workspace.json {wid}: {e}")

        # 3) storage.json
        try:
            result.actions.extend(
                vsc.update_storage_json(self.storage_json, src, dst, dry_run=dry_run)
            )
        except (OSError, json.JSONDecodeError) as e:
            result.errors.append(f"storage.json: {e}")

        # 4) glass.localAgentProjects.v1
        def mutate_glass(data: Any) -> tuple[Any, list[str]]:
            actions: list[str] = []
            if not isinstance(data, list):
                return data, actions
            for p in data:
                ws = p.get("workspace") or {}
                uri = ws.get("uri") or {}
                path = uri.get("fsPath") or uri.get("path")
                if not path or not paths_equal(path, src):
                    continue
                if vsc.rewrite_uri_obj(uri, src, dst):
                    actions.append(f"glass uri -> {dst}")
                new_name = abspath(dst).name
                if p.get("name") != new_name:
                    actions.append(f"glass name {p.get('name')!r} -> {new_name!r}")
                    p["name"] = new_name
            return data, actions

        try:
            result.actions.extend(
                vsc.update_item_table_json(
                    self.state_db, "glass.localAgentProjects.v1", mutate_glass, dry_run=dry_run
                )
            )
        except Exception as e:  # noqa: BLE001 — surface DB lock/etc to caller
            result.errors.append(f"glass.localAgentProjects: {e}")

        # 5) workspaceMetadata.entries
        def mutate_meta(data: Any) -> tuple[Any, list[str]]:
            actions: list[str] = []
            entries = data.get("entries") if isinstance(data, dict) else data
            if not isinstance(entries, list):
                return data, actions
            for e in entries:
                if not isinstance(e, dict):
                    continue
                touched = False
                if "folderUri" in e:
                    nv, ch = vsc.rewrite_uri_string(e["folderUri"], src, dst)
                    if ch:
                        e["folderUri"] = nv
                        touched = True
                if "displayPath" in e and isinstance(e["displayPath"], str):
                    if paths_equal(e["displayPath"], src):
                        e["displayPath"] = str(abspath(dst))
                        touched = True
                for p in e.get("paths") or []:
                    if not isinstance(p, dict):
                        continue
                    if "displayPath" in p and isinstance(p["displayPath"], str):
                        if paths_equal(p["displayPath"], src):
                            p["displayPath"] = str(abspath(dst))
                            touched = True
                    if isinstance(p.get("uri"), dict) and vsc.rewrite_uri_obj(p["uri"], src, dst):
                        touched = True
                if touched:
                    actions.append(f"workspaceMetadata -> {dst}")
            return data, actions

        try:
            result.actions.extend(
                vsc.update_item_table_json(
                    self.state_db, "workspaceMetadata.entries", mutate_meta, dry_run=dry_run
                )
            )
        except Exception as e:  # noqa: BLE001
            result.errors.append(f"workspaceMetadata: {e}")

        if not result.actions and not result.errors:
            result.actions.append("(no cursor bindings found)")
        return result
