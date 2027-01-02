# Third-party components

The MIT licence in `LICENSE` covers the files written for this project. These
parts come from elsewhere and keep their own licences:

| Path | What | Licence |
|---|---|---|
| `dom0/cde` (submodule) | CDE panel and theme, fork of [netrunner01/cde](https://github.com/netrunner01/cde); most files added by the fork carry MIT headers, the rest are GPL-3.0-or-later like the panel | GPL-3.0-or-later |
| `dom0/cde/icon_themes/NsCDE`, `browsers/firefox/chrome/icons`, `template/payload/share/claws-mail-themes/CDE` (resized and combined; full licence text in its COPYING) | NsCDE icon theme, [NsCDE/NsCDE](https://github.com/NsCDE/NsCDE) | GPL-3.0 |
| `dom0/cde/scripts/colors` | colors.py 0.2.2 (PyPI) | MIT |
| `dom0/qubes-top` (submodule) | [renehoj/qubes-top](https://github.com/renehoj/qubes-top), fork with the changes as commits | no licence file upstream |
| `dom0/kde/kwin/*.patch` | changes to [KWin](https://invent.kde.org/plasma/kwin); `nested-commits.patch` and `frame-painted.patch` follow changes by KDE | LGPL-2.1, LGPL-3.0 or GPL-2.0-or-later, as the KWin files they change |
| `fonts/charis-sil` | Charis SIL, SIL Global | SIL Open Font License 1.1 (`OFL.txt`) |
| `dom0/icons/cdemotif-qubes.png` | `qubes-logo-icon.png` from qubes-artwork 4.3.9, renamed | CC BY-SA 4.0 or GPL-2.0 |

The built tarballs (`./build.sh`) contain all of the above, so they are
distributed under the GPL-3.0 terms of the panel and the terms listed here.
qubes-top has no licence, so built tarballs are not published as release
assets: build them yourself.
