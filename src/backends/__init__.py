# Copyright (C) 2026 Lenik <mv-smart@bodz.net>
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Built-in session backends. Add new backends here for future tools."""

from __future__ import annotations

from backends.base import Backend
from backends.cursor import CursorBackend
from backends.windsurf import DevinBackend, WindsurfBackend

# Registry order = detect/migrate order. Future backends (e.g. Claude Code,
# Continue, Zed) plug in here.
BUILTIN_BACKENDS: list[type] = [
    CursorBackend,
    WindsurfBackend,
    DevinBackend,
]


def load_backends(
    enabled: set[str] | None = None,
    disabled: set[str] | None = None,
) -> list[Backend]:
    disabled = disabled or set()
    backends: list[Backend] = []
    for cls in BUILTIN_BACKENDS:
        name = cls.name  # type: ignore[attr-defined]
        if name in disabled:
            continue
        if enabled is not None and name not in enabled:
            continue
        backends.append(cls())  # type: ignore[call-arg]
    return backends


def list_backend_names() -> list[str]:
    return [cls.name for cls in BUILTIN_BACKENDS]  # type: ignore[attr-defined]
