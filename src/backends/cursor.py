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
from paths import abspath, cursor_project_slug, cursor_workspace_id, file_uri, paths_equal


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

    @staticmethod
    def _merge_composer_data(src_db: Path, dst_db: Path) -> None:
        """Copy historical selectedComposerIds from src workspace DB into dst."""
        import sqlite3

        if not src_db.is_file() or not dst_db.is_file():
            return
        scon = sqlite3.connect(str(src_db))
        dcon = sqlite3.connect(str(dst_db))
        try:
            scur = scon.cursor()
            dcur = dcon.cursor()
            scur.execute("select value from ItemTable where key='composer.composerData'")
            dcur.execute("select value from ItemTable where key='composer.composerData'")
            srow, drow = scur.fetchone(), dcur.fetchone()
            if not srow:
                return
            sdata = json.loads(srow[0])
            ddata = (
                json.loads(drow[0])
                if drow
                else {
                    "selectedComposerIds": [],
                    "lastFocusedComposerIds": [],
                    "hasMigratedComposerData": False,
                    "hasMigratedMultipleComposers": True,
                }
            )
            merged: list[str] = []
            for cid in (sdata.get("selectedComposerIds") or []) + (
                ddata.get("selectedComposerIds") or []
            ):
                if cid not in merged:
                    merged.append(cid)
            if not merged:
                return
            ddata["selectedComposerIds"] = merged
            ddata["lastFocusedComposerIds"] = [merged[0]]
            ddata["hasMigratedMultipleComposers"] = True
            dcur.execute(
                "insert or replace into ItemTable(key, value) values(?, ?)",
                ("composer.composerData", json.dumps(ddata)),
            )
            dcon.commit()
        finally:
            scon.close()
            dcon.close()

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

        # 2) workspaceStorage: rename folder by path+inode id, then fix workspace.json
        # Cursor keys storage as md5(fsPath + ino). Updating workspace.json alone is not
        # enough — reopening the new path creates an empty workspace under the new id.
        try:
            ino = dst.stat().st_ino if dst.exists() else src.stat().st_ino
        except OSError as e:
            result.errors.append(f"stat for workspace id: {e}")
            ino = None

        old_wid = cursor_workspace_id(src, ino=ino) if ino is not None else None
        new_wid = cursor_workspace_id(dst, ino=ino) if ino is not None else None
        id_map: dict[str, str] = {}

        if old_wid and new_wid and old_wid != new_wid:
            old_dir = self.ws_root / old_wid
            new_dir = self.ws_root / new_wid
            if old_dir.is_dir() and not new_dir.exists():
                result.actions.append(
                    f"rename workspaceStorage/{old_wid} -> {new_wid}"
                )
                if not dry_run:
                    shutil.move(str(old_dir), str(new_dir))
                    vsc.update_workspace_json(new_dir / "workspace.json", dst, dry_run=False)
                id_map[old_wid] = new_wid
            elif old_dir.is_dir() and new_dir.is_dir():
                result.actions.append(
                    f"merge workspaceStorage/{old_wid} composers into {new_wid}"
                )
                if not dry_run:
                    self._merge_composer_data(old_dir / "state.vscdb", new_dir / "state.vscdb")
                    vsc.update_workspace_json(new_dir / "workspace.json", dst, dry_run=False)
                    bak = Path(str(old_dir) + ".bak-pre-id-migrate")
                    if not bak.exists():
                        shutil.move(str(old_dir), str(bak))
                id_map[old_wid] = new_wid
            elif new_dir.is_dir():
                result.actions.append(f"workspaceStorage already at {new_wid}")
                if not dry_run:
                    vsc.update_workspace_json(new_dir / "workspace.json", dst, dry_run=False)
                id_map[old_wid] = new_wid

        # Also rewrite any workspace.json still keyed only by folder URI match
        for wid, wj in vsc.find_workspace_storage_ids(self.ws_root, src):
            if wid in id_map:
                continue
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
                matched = bool(path and paths_equal(path, src))
                if not matched and ws.get("id") in id_map:
                    matched = True
                if not matched:
                    continue
                if path and paths_equal(path, src):
                    if vsc.rewrite_uri_obj(uri, src, dst):
                        actions.append(f"glass uri -> {dst}")
                elif not path:
                    uri["fsPath"] = str(abspath(dst))
                    uri["path"] = str(abspath(dst))
                    uri["external"] = file_uri(dst)
                    actions.append(f"glass uri -> {dst}")
                new_name = abspath(dst).name
                if p.get("name") != new_name:
                    actions.append(f"glass name {p.get('name')!r} -> {new_name!r}")
                    p["name"] = new_name
                if new_wid and ws.get("id") != new_wid:
                    actions.append(f"glass workspaceId {ws.get('id')} -> {new_wid}")
                    ws["id"] = new_wid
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
                if touched or e.get("workspaceId") in id_map:
                    if new_wid and e.get("workspaceId") != new_wid:
                        e["workspaceId"] = new_wid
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

        # 6) global composerHeaders.workspaceId — agent sidebar lists chats from here
        if id_map and new_wid:
            try:
                n = self._retarget_composer_headers(
                    id_map,
                    new_name=abspath(dst).name,
                    dry_run=dry_run,
                    dst=dst,
                )
                if n:
                    result.actions.append(
                        f"composerHeaders: retargeted {n} chat(s) -> workspace {new_wid}"
                    )
            except Exception as e:  # noqa: BLE001
                result.errors.append(f"composerHeaders: {e}")

        if not result.actions and not result.errors:
            result.actions.append("(no cursor bindings found)")
        return result

    def _retarget_composer_headers(
        self,
        id_map: dict[str, str],
        *,
        new_name: str,
        dry_run: bool,
        dst: Path | None = None,
    ) -> int:
        """Move composerHeaders rows from old workspace ids to the new id.

        Also rewrites embedded ``workspaceIdentifier`` in the JSON value —
        the agent sidebar filters on that, not only the workspaceId column.
        """
        import sqlite3

        if not self.state_db.is_file():
            return 0
        dst_path = str(abspath(dst)) if dst is not None else None
        con = sqlite3.connect(str(self.state_db), timeout=60)
        try:
            cur = con.cursor()
            updated = 0
            for old_wid, new_wid in id_map.items():
                cur.execute(
                    "select composerId, value from composerHeaders where workspaceId=?",
                    (old_wid,),
                )
                rows = cur.fetchall()
                for cid, val in rows:
                    data: dict[str, Any]
                    try:
                        data = json.loads(val) if val else {}
                    except json.JSONDecodeError:
                        data = {}
                    if new_name and not data.get("name"):
                        data["name"] = new_name
                    if dst_path:
                        data["workspaceIdentifier"] = {
                            "id": new_wid,
                            "uri": {
                                "$mid": 1,
                                "fsPath": dst_path,
                                "external": file_uri(dst_path),
                                "path": dst_path,
                                "scheme": "file",
                            },
                        }
                    new_val = json.dumps(data, separators=(",", ":")) if data else val
                    updated += 1
                    if not dry_run:
                        cur.execute(
                            "update composerHeaders set workspaceId=?, value=? "
                            "where composerId=? and workspaceId=?",
                            (new_wid, new_val, cid, old_wid),
                        )
            if updated and not dry_run:
                con.commit()
            return updated
        finally:
            con.close()
