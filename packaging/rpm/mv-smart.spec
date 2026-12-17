# Version is injected by packaging/rpm/Makefile via `zfr version`.
# RPM Version cannot contain '-'; use `zfr version -r` (hyphens → '_').
# srcversion is the unsanitized Meson/git version and names the tarball.
%{!?version:%global version 0.0.0}
%{!?srcversion:%global srcversion %{version}}

%global debug_package %{nil}

Name:           mv-smart
Version:        %{version}
Release:        1%{?dist}
Summary:        mv with Cursor/Windsurf/Devin session refactor

License:        AGPL-3.0-or-later
BuildArch:      noarch
URL:            https://github.com/lenik/mv-smart
Packager:       Lenik <mv-smart@bodz.net>
Source0:        %{name}-%{srcversion}.tar.xz

BuildRequires:  meson
BuildRequires:  ninja-build
BuildRequires:  python3
BuildRequires:  gettext
BuildRequires:  asciidoctor

Requires:       python3

%description
mv-smart moves files like mv(1), then rewrites IDE/agent session bindings
so chats stay attached (Cursor/Grok Build, Windsurf, Devin).

%prep
%setup -q -n %{name}-%{srcversion}

%build
meson setup build \
    --prefix=%{_prefix} \
    --bindir=%{_bindir} \
    --datadir=%{_datadir} \
    --mandir=%{_mandir} \
    --sysconfdir=%{_sysconfdir} \
    --localstatedir=%{_localstatedir} \
    --buildtype=plain
meson compile -C build

%install
meson install -C build --destdir=%{buildroot}

%files
%{_bindir}/mv-smart
%{_bindir}/runtime.py
%{_bindir}/paths.py
%{_bindir}/backends/
%{_datadir}/bash-completion/completions/mv-smart
%{_mandir}/man1/mv-smart.1*
%{_datadir}/locale/*/LC_MESSAGES/mv-smart.mo
%{_datadir}/doc/mv-smart/
%changelog
* Thu Aug 20 2026 Lenik <mv-smart@bodz.net>
- Align spec with debian/control (Meson, AGPL-3.0-or-later).
- Version comes from `zfr version`, the same method meson.build uses.
