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
| **cursor** | Cursor / Grok Build：`~/.cursor/projects/<slug>`、workspaceStorage（`md5(path+inode)`）、`storage.json`、`glass.localAgentProjects`、`workspaceMetadata`、`composerHeaders` |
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

## 注意

- 尽量先关闭正在使用该路径的 Cursor/Windsurf 窗口；应用运行时
  `state.vscdb` 可能被锁定。
- Cursor 项目 slug = 去掉开头 `/` 的绝对路径，并把 `/`、`_` 和空格换成 `-`。
- Cursor 单文件夹 workspaceStorage 的 id = 绝对路径与目录 inode 拼接后的 MD5。
  重命名会保留 inode，因此 `mv-smart` 会移动该目录并改写 `composerHeaders`。
- Cascade 的 `.pb` 聊天文件按 UUID 存放，不会改写。
- 若路径已经改名，请先退出 Cursor，再运行 `scripts/repair-cursor-sessions`
  把聊天重新绑到新路径。

## 许可证

Copyright (C) 2026 Lenik <mv-smart@bodz.net>

以 **AGPL-3.0-or-later** 授权。
本项目明确反对 AI 剥削与 AI 霸权，并拒绝无脑 MIT 式授权以及政治上幼稚的
BSD 式授权。详见 `LICENSE`。
