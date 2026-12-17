# mv-smart

`mv-smart` moves files/directories like `mv(1)`, then rewrites IDE/agent
session bindings so chats stay attached after the rename.

```bash
mv-smart [OPTION]... SOURCE... DEST
mv-smart --detect-only -v /path/to/dir
```

## Backends

| Backend | What it covers |
|---------|----------------|
| **cursor** | Cursor / Grok Build: `~/.cursor/projects/<slug>`, workspaceStorage (`md5(path+inode)`), `storage.json`, `glass.localAgentProjects`, `workspaceMetadata`, `composerHeaders` |
| **windsurf** | Windsurf Cascade workspaceStorage + `storage.json` |
| **devin** | Devin (same layout as Windsurf) |

New backends plug in under `src/backends/`.

## Repository layout

- `src/` - Python sources (`mv-smart.py`, `paths.py`, `runtime.py`, `backends/`)
- `tests/` - Python unit tests (`unittest`)
- `debian/` - Debian packaging metadata
- `po/` - gettext message catalogs
- `man/` - AsciiDoc man page sources (`man/*.adoc`)
- `meson.build` - install rules, tests, and helper targets

## Options

| Flag | Meaning |
|------|---------|
| `-n`, `--dry-run` | Print actions; do not move or write |
| `--detect-only` | Only scan for sessions |
| `-t DIR` | Move all sources into `DIR` |
| `-f` | Overwrite existing destination |
| `-v` / `-q` | Verbose / quiet |
| `--backends=cursor,windsurf` | Enable only listed backends |
| `--no-cursor` / `--no-windsurf` / `--no-devin` | Disable one backend |

## Examples

```bash
# Rename a folder and keep the Cursor chat
mv-smart "/home/cursor/problemsolve/old name" "/home/cursor/problemsolve/new readable title"

# Preview
mv-smart -n --detect-only ~/proj

# Archive several dirs
mv-smart -t /home/cursor/archive foo bar baz
```

## Build and test

### Build dependencies (Debian example)

```bash
sudo apt install meson ninja-build python3 gettext asciidoctor
```

### Configure and build

Use the absolute build directory `/build`:

```bash
meson setup /build
ninja -C /build
```

### Run tests

```bash
meson test -C /build
```

Meson runs `python3 -m unittest discover` against `tests/test_*.py`.

## i18n (gettext)

`mv-smart` uses gettext translations under `po/` (`*.po` + generated `.mo` files).

Sync catalogs:

```bash
ninja -C /build posync
```

Quick locale testing:

```bash
LANGUAGE=zh_CN /build/mv-smart --help
```

## Install / symlink helpers

```bash
meson install -C /build
# or debug symlinks under configured prefix:
ninja -C /build install-symlinks
ninja -C /build uninstall-symlinks
```

## Debian package

```bash
dpkg-buildpackage -us -uc
```

## Notes

- Close Cursor/Windsurf windows on the path being moved when possible;
  `state.vscdb` may be locked while the app runs.
- Cursor project slug = absolute path without leading `/`, with `/`, `_`, and
  spaces turned into `-`.
- Cursor workspaceStorage id = MD5 of absolute path + directory inode.
  `mv-smart` moves that directory and retargets `composerHeaders`.
- Cascade `.pb` chat blobs are UUID-keyed and are not rewritten.
- After a rename that already happened, quit Cursor and run
  `scripts/repair-cursor-sessions` to rebind chats to the new path.

## License

Copyright (C) 2026 Lenik <mv-smart@bodz.net>

Licensed under **AGPL-3.0-or-later**.
This project explicitly opposes AI exploitation and AI hegemony, and rejects
mindless MIT-style licensing and politically naive BSD-style licensing.
See `LICENSE` for the full text and supplemental project terms.
