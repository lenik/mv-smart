#!/usr/bin/env python3
# Copyright (C) 2026 Lenik <mv-smart@bodz.net>
# SPDX-License-Identifier: AGPL-3.0-or-later
#
# Runtime helpers for mv-smart (i18n + version).

from __future__ import annotations

import gettext
import locale
import os
from pathlib import Path

TEXT_DOMAIN = "mv-smart"


def init_i18n(argv0: str) -> gettext.NullTranslations:
    locale.setlocale(locale.LC_ALL, "")

    localedir = os.environ.get("MV_SMART_LOCALEDIR")
    if not localedir and "/" in argv0:
        build_po = Path(argv0).resolve().parent / "po"
        if build_po.is_dir():
            localedir = str(build_po)

    trans = gettext.translation(TEXT_DOMAIN, localedir=localedir, fallback=True)
    trans.install()
    return trans


def program_version() -> str:
    """Return package version from VERSION / env, else 'dev'."""
    env = os.environ.get("MV_SMART_VERSION")
    if env:
        return env.lstrip("v")
    here = Path(__file__).resolve().parent
    candidates = [here / "VERSION", here.parent / "VERSION"]
    # src/runtime.py → project root VERSION
    if here.name == "src":
        candidates.append(here.parent / "VERSION")
    for candidate in candidates:
        if candidate.is_file():
            text = candidate.read_text(encoding="utf-8").strip()
            if text:
                return text.lstrip("v")
    return "dev"
