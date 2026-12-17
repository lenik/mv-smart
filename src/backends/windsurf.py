# Copyright (C) 2026 Lenik <mv-smart@bodz.net>
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Windsurf and Devin (Cascade) session migration.

Both are VS Code forks sharing:
  ~/.config/{Windsurf,Devin}/User/workspaceStorage/<id>/workspace.json
  ~/.config/{Windsurf,Devin}/User/globalStorage/storage.json

Cascade chat blobs under ~/.codeium/windsurf/ are UUID-keyed and usually do
not embed absolute workspace paths; we leave them alone.
"""

from __future__ import annotations

import json
from pathlib import Path

from backends.base import Finding, MigrateResult
from backends import vscode_layout as vsc
from paths import abspath


class _VscodeForkBackend:
    """Base for Windsurf / Devin."""

    name: str
    description: str
    app_dirname: str

    def __init__(self, config_home: Path | None = None):
        home = vsc.home()
        root = (config_home or home / ".config" / self.app_dirname) / "User"
        self.user_root = root
        self.ws_root = root / "workspaceStorage"
        self.storage_json = root / "globalStorage" / "storage.json"

    def detect(self, src: Path) -> list[Finding]:
        src = abspath(src)
        findings: list[Finding] = []
        for wid, wj in vsc.find_workspace_storage_ids(self.ws_root, src):
            findings.append(
                Finding(
                    kind=f"{self.name}-workspace",
                    detail=f"{self.app_dirname} workspaceStorage/{wid}",
                    path=wj,
                )
            )
        # storage.json may reference the folder even without workspaceStorage
        if self.storage_json.is_file():
            try:
                text = self.storage_json.read_text()
            except OSError:
                text = ""
            marker = str(src)
            # Prefer exact path segment match via encoded or raw form
            from urllib.parse import quote

            if marker in text or quote(marker, safe="/") in text:
                # Only report if we didn't already find workspaceStorage, or always as hint
                if not findings:
                    findings.append(
                        Finding(
                            kind=f"{self.name}-storage",
                            detail=f"{self.app_dirname} storage.json mentions path",
                            path=self.storage_json,
                        )
                    )
        return findings

    def migrate(self, src: Path, dst: Path, *, dry_run: bool = False) -> MigrateResult:
        src, dst = abspath(src), abspath(dst)
        result = MigrateResult(backend=self.name)

        hits = vsc.find_workspace_storage_ids(self.ws_root, src)
        for wid, wj in hits:
            try:
                result.actions.append(vsc.update_workspace_json(wj, dst, dry_run=dry_run))
            except (OSError, json.JSONDecodeError) as e:
                result.errors.append(f"{self.app_dirname} workspace.json {wid}: {e}")

        try:
            actions = vsc.update_storage_json(self.storage_json, src, dst, dry_run=dry_run)
            result.actions.extend(actions)
        except (OSError, json.JSONDecodeError) as e:
            result.errors.append(f"{self.app_dirname} storage.json: {e}")

        if not result.actions and not result.errors:
            result.actions.append(f"(no {self.name} bindings found)")
        return result


class WindsurfBackend(_VscodeForkBackend):
    name = "windsurf"
    description = "Windsurf (Cascade) workspace bindings"
    app_dirname = "Windsurf"


class DevinBackend(_VscodeForkBackend):
    name = "devin"
    description = "Devin (Windsurf-based) workspace bindings"
    app_dirname = "Devin"
