# mv-smart

`mv-smart` 像 `mv(1)` 一样移动文件/目录，并同步改写 IDE/agent 的 session
绑定，使聊天记录在重命名后仍然挂在新路径上。

```bash
mv-smart [OPTION]... SOURCE... DEST
mv-smart --detect-only -v /path/to/dir
```

## 后端

| 后端 | 覆盖范围 |
|------|----------|
| **cursor** | Cursor / Grok Build：`~/.cursor/projects/<slug>`、workspaceStorage、`storage.json`、`glass.localAgentProjects`、`workspaceMetadata` |
| **windsurf** | Windsurf Cascade 的 workspaceStorage + `storage.json` |
| **devin** | Devin（布局与 Windsurf 相同） |

新后端放在 `src/backends/`。

## 仓库布局

- `src/` - Python 源码（`mv-smart.py`、`paths.py`、`runtime.py`、`backends/`）
- `tests/` - Python 单元测试（`unittest`）
- `debian/` - Debian 打包元数据
- `po/` - gettext 消息目录
- `man/` - AsciiDoc man 页源（`man/*.adoc`）
- `meson.build` - 安装规则、测试与辅助目标

## 选项

| 选项 | 含义 |
|------|------|
| `-n`, `--dry-run` | 只打印动作，不移动、不写盘 |
| `--detect-only` | 只扫描 session |
| `-t DIR` | 把所有源移动到 `DIR` |
| `-f` | 覆盖已存在的目标 |
| `-v` / `-q` | 详细 / 安静 |
| `--backends=cursor,windsurf` | 只启用列出的后端 |
| `--no-cursor` / `--no-windsurf` / `--no-devin` | 禁用某一个后端 |

## 示例

```bash
mv-smart "/home/cursor/problemsolve/old name" "/home/cursor/problemsolve/new readable title"
mv-smart -n --detect-only ~/proj
mv-smart -t /home/cursor/archive foo bar baz
```

## 构建与测试

```bash
sudo apt install meson ninja-build python3 gettext asciidoctor
meson setup /build
ninja -C /build
meson test -C /build
```

请使用绝对构建目录 `/build`。

## 国际化

```bash
ninja -C /build posync
LANGUAGE=zh_CN /build/mv-smart --help
```

## 安装

```bash
meson install -C /build
ninja -C /build install-symlinks
ninja -C /build uninstall-symlinks
```

## 许可证

Copyright (C) 2026 Lenik <mv-smart@bodz.net>

以 **AGPL-3.0-or-later** 授权。
本项目明确反对 AI 剥削与 AI 霸权，并拒绝无脑 MIT 式授权以及政治上幼稚的
BSD 式授权。详见 `LICENSE`。
