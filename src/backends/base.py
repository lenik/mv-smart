# Copyright (C) 2026 Lenik <mv-smart@bodz.net>
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Session-backend plugin interface."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol


@dataclass
class Finding:
    """One detected session/workspace binding for a source path."""

    kind: str
    detail: str
    path: Path | None = None


@dataclass
class MigrateResult:
    backend: str
    actions: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


class Backend(Protocol):
    name: str
    description: str

    def detect(self, src: Path) -> list[Finding]:
        """Return findings if `src` has sessions managed by this backend."""

    def migrate(self, src: Path, dst: Path, *, dry_run: bool = False) -> MigrateResult:
        """Rewrite references from `src` to `dst` after the filesystem move."""
