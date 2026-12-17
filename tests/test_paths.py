#!/usr/bin/env python3
# Copyright (C) 2026 Lenik <mv-smart@bodz.net>
# SPDX-License-Identifier: AGPL-3.0-or-later

import hashlib
import tempfile
import unittest
from pathlib import Path

from paths import (
    cursor_project_slug,
    cursor_workspace_id,
    file_uri,
    resolve_moves,
    uri_to_path,
)


class PathTests(unittest.TestCase):
    def test_cursor_slug(self):
        self.assertEqual(
            cursor_project_slug("/home/cursor/problemsolve/aws dual eip"),
            "home-cursor-problemsolve-aws-dual-eip",
        )
        self.assertEqual(
            cursor_project_slug("/home/cursor/problemsolve/hdmispk_nosound"),
            "home-cursor-problemsolve-hdmispk-nosound",
        )
        self.assertEqual(
            cursor_project_slug("/xxx/vncviewerproblem"),
            "xxx-vncviewerproblem",
        )
        self.assertEqual(
            cursor_project_slug("/home/GaoYunLiang/s1"),
            "home-GaoYunLiang-s1",
        )

    def test_cursor_workspace_id(self):
        path = "/home/cursor/problemsolve/cjkindent"
        ino = 16428751
        expected = hashlib.md5()
        expected.update(path.encode("utf-8"))
        expected.update(str(ino).encode("utf-8"))
        self.assertEqual(
            cursor_workspace_id(path, ino=ino),
            expected.hexdigest(),
        )
        self.assertEqual(
            cursor_workspace_id(path, ino=ino),
            "5ca54eb2a019f5cdd54dc4a5c0bb9ee1",
        )

    def test_file_uri_roundtrip(self):
        p = Path("/home/cursor/problemsolve/a b")
        uri = file_uri(p)
        self.assertEqual(uri, "file:///home/cursor/problemsolve/a%20b")
        self.assertEqual(uri_to_path(uri), p)

    def test_resolve_rename(self):
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "old"
            src.mkdir()
            pairs = resolve_moves([str(src)], str(Path(td) / "new"))
            self.assertEqual(len(pairs), 1)
            self.assertEqual(pairs[0][1], Path(td) / "new")

    def test_resolve_into_dir(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            a = d / "a"
            b = d / "b"
            dest = d / "out"
            a.mkdir()
            b.mkdir()
            dest.mkdir()
            pairs = resolve_moves([str(a), str(b)], str(dest))
            self.assertEqual([p[1] for p in pairs], [dest / "a", dest / "b"])


if __name__ == "__main__":
    unittest.main()
