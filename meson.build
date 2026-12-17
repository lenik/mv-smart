project(
    'mv-smart',
    version: run_command(
        'sh',
        '-c', '''
        v=$(
            command -v zfr >/dev/null 2>&1 && zfr version 2>/dev/null || true
        )
        if [ -z "$v" ] && [ -f VERSION ]; then
            v=$(head -n1 VERSION | tr -d '\r')
            v=${v#v}
        fi
        if [ -z "$v" ]; then
            v="0.0.0" # FIXED TO 0.0.0, DO NOT MODIFY
        fi
        printf '%s' "$v"
        ''',
        check: false,
    ).stdout().strip(),
    license: 'AGPL-3.0-or-later',
)

project_author = 'Lenik'
project_email = 'mv-smart@bodz.net'
project_year = 2026

py = import('python').find_installation('python3')
fs = import('fs')
asciidoctor = find_program('asciidoctor', required: true)

prefix = get_option('prefix')
bindir = prefix / get_option('bindir')
datadir = prefix / get_option('datadir')
localedir = prefix / get_option('localedir')
mandir = prefix / get_option('mandir')
pkgdocdir = datadir / 'doc' / meson.project_name()
pkglibdir = datadir / meson.project_name()

subdir('po')

mv_smart_exe = custom_target(
    'mv-smart',
    input: 'src/mv-smart.py',
    output: 'mv-smart',
    command: [
        py,
        '-c',
        'import os, shutil, sys; shutil.copyfile(sys.argv[1], sys.argv[2]); os.chmod(sys.argv[2], 0o755)',
        '@INPUT@',
        '@OUTPUT@',
    ],
    build_by_default: true,
    install: true,
    install_dir: bindir,
)

foreach mod : ['runtime.py', 'paths.py']
    custom_target(
        mod,
        input: 'src' / mod,
        output: mod,
        command: ['cp', '@INPUT@', '@OUTPUT@'],
        build_by_default: true,
        install: true,
        install_dir: pkglibdir,
    )
endforeach

# Uninstalled @BUILD_ROOT@/mv-smart reads VERSION beside runtime.py.
custom_target(
    'VERSION',
    input: 'VERSION',
    output: 'VERSION',
    command: ['cp', '@INPUT@', '@OUTPUT@'],
    build_by_default: true,
    install: true,
    install_dir: pkglibdir,
)

# Mirror src/backends into the builddir so uninstalled @BUILD_ROOT@/mv-smart works.
backends_inputs = files(
    'src/backends/__init__.py',
    'src/backends/base.py',
    'src/backends/cursor.py',
    'src/backends/vscode_layout.py',
    'src/backends/windsurf.py',
)
backends_sync = custom_target(
    'backends',
    input: backends_inputs,
    output: 'backends.stamp',
    command: [
        py,
        '-c',
        '''
import os, shutil, sys
outdir = sys.argv[1]
os.makedirs(os.path.join(outdir, "backends"), exist_ok=True)
for src in sys.argv[2:]:
    shutil.copy2(src, os.path.join(outdir, "backends", os.path.basename(src)))
open(os.path.join(outdir, "backends.stamp"), "w").close()
        ''',
        '@OUTDIR@',
        '@INPUT@',
    ],
    build_by_default: true,
)

install_data(
    [
        'src/backends/__init__.py',
        'src/backends/base.py',
        'src/backends/cursor.py',
        'src/backends/vscode_layout.py',
        'src/backends/windsurf.py',
    ],
    install_dir: pkglibdir / 'backends',
)

install_data(
    'mv-smart.bash',
    install_dir: datadir / 'bash-completion' / 'completions',
    rename: 'mv-smart',
)

install_data(
    [
        'LICENSE',
        'README.md',
        'README-zh_CN.md',
    ],
    install_dir: pkgdocdir,
)

test(
    'python-unit',
    py,
    args: ['-m', 'unittest', 'discover', '-s', (meson.project_source_root() / 'tests'), '-p', 'test_*.py'],
    env: [
        'PYTHONPATH=' + (meson.project_source_root() / 'src'),
        'MV_SMART_LOCALEDIR=' + (meson.project_build_root() / 'po'),
    ],
)

run_target(
    'posync',
    command: [
        find_program('zfr'),
        'translate',
        '--sync',
        '-C', meson.project_source_root(),
    ],
)

run_target(
    'look',
    command: [
        find_program('zfr'),
        'build',
        '--look',
        '-C', meson.project_source_root(),
        '-b', meson.project_build_root(),
    ],
)

run_target(
    'install-symlinks',
    command: [
        'bash',
        meson.project_source_root() / 'scripts' / 'install-symlinks.sh',
        meson.project_source_root(),
        meson.project_build_root(),
        get_option('prefix'),
        bindir,
        datadir,
        mandir,
    ],
)

run_target(
    'uninstall-symlinks',
    command: [
        'bash',
        meson.project_source_root() / 'scripts' / 'uninstall-symlinks.sh',
        meson.project_source_root(),
        meson.project_build_root(),
        get_option('prefix'),
        bindir,
        datadir,
        mandir,
    ],
)

puffs = [
    'mv-smart',
]
foreach puff : puffs
  custom_target(
    puff + '-man',
    input: 'man' / (puff + '.adoc'),
    output: puff + '.1',
    command: [
      asciidoctor,
      '-b', 'manpage',
      '-a', 'project-version=' + meson.project_version(),
      '-a', 'project-year=@0@'.format(project_year),
      '-a', 'project-author=' + project_author,
      '-a', 'project-email=' + project_email,
      '-o', '@OUTPUT@',
      '@INPUT@',
    ],
    build_by_default: true,
    install: true,
    install_dir: mandir / 'man1',
  )
endforeach
