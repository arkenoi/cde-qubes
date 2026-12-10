# CDE desktop for Qubes OS 4.3

A Common Desktop Environment (CDE / Motif) look for Qubes OS 4.3: a CDE front
panel in dom0 that knows about qubes, and the matching GTK, Qt, browser and
Obsidian look inside the templates. Qubes label colours on window frames are
kept exactly.

The dom0 panel is a fork of [netrunner01/cde](https://github.com/netrunner01/cde)
(CDE 1.5.3). For Qubes it adds:

- the Qubes menu cascading out of a panel drawer;
- a system tray in the panel, with icons on the panel colour, where clicking an
  app's icon brings its window forward;
- a workspace hover preview and a window list per workspace;
- favorite qubes per workspace, which the file manager, terminal, browser and
  calendar buttons follow; without favorites the browser button opens a new
  disposable of the default disposable template;
- a CPU meter (xentop) that opens Qubes Top;
- per-workspace wallpapers with the Qubes logo;
- dom0 window frames in the palette's colours;
- CDE icons for the Qubes tools and qube classes;
- a panel that folds into a thin strip.

## Status

The dom0 panel has run on a Qubes 4.3 dom0, but the newer features, and the
security fixes below, have been tested only in an X sandbox off dom0, with fake
qube data and a fake Qubes GUI daemon; `dom0/README.txt` says which. The
template installer has been run on real templates, but its latest changes (for
Whonix) have been tested only in a sandbox.

dom0 is the most trusted part of Qubes, so read what you install there. The
panel reads data that qubes control: window titles and classes, tray icons,
app menu entries, and the process lists in Qubes Top. An audit of every place
that data reaches (December 2026) found no way for a qube to run code or write
files in dom0. It found ways to spoof dom0's own UI, to make a dom0 button start
a qube's app, and to freeze the panel. These are fixed and re-checked against
the fixed code. Two remain only reduced:
- A qube can still keep Qubes Top busy with a huge process list. It slows down
  but doesn't freeze.
- Right after you click a qube's tray icon, the panel can still bring that
  qube's window forward if you've stayed in the window you were using.

## Repository layout

| Path | Contents |
|---|---|
| `dom0/` | dom0 installer (`install-dom0.sh`, `uninstall-dom0.sh`, `traybox.py`), docs, icons, icon generators |
| `dom0/cde` | submodule: [arkenoi/cde](https://github.com/arkenoi/cde) branch `qubes`, the panel |
| `dom0/qubes-top` | submodule: [arkenoi/qubes-top](https://github.com/arkenoi/qubes-top) branch `cde` |
| `template/` | template installer: `install-template.sh` runs in dom0 and sets up each template; `payload/` is what goes in; `src/` holds generators |
| `src/cde-decor` | small GTK 3 module that lets xfce4-terminal's CDE frame follow "Window Borders" |
| `browsers/` | Firefox userChrome/userContent, Chromium colour theme and page-controls extension |
| `obsidian/` | Obsidian theme |
| `fonts/charis-sil` | Charis SIL (OFL) |

## Build

```sh
git clone --recurse-submodules https://github.com/arkenoi/cde-qubes.git
cd cde-qubes && ./build.sh
```

This writes `dist/cde-qubes43-dom0.tar.gz` and
`dist/cde-qubes43-template.tar.gz`. It needs git, tar and a C compiler (no GTK
headers). Build in a qube, never in dom0.

## Install

Copy the tarballs into dom0 from the qube that built them. In dom0:

```sh
qvm-run --pass-io BUILDQUBE 'cat cde-qubes/dist/cde-qubes43-dom0.tar.gz' > ~/cde-qubes43-dom0.tar.gz
tar xzf ~/cde-qubes43-dom0.tar.gz -C ~ && cd ~/cde-qubes43-dom0
./install-dom0.sh --help
```

Copying files into dom0 is what Qubes warns against, so check what you copy.
`dom0/README.txt` and `template/README.txt` describe every option, what is
changed and how to undo it.

## Upstream fixes

Bugs found in the upstream panel are on their own branches in
[arkenoi/cde](https://github.com/arkenoi/cde), one fix per branch on top of
upstream `main` (`fix/*`). They are merged into `qubes`. The Windows process
list for Qubes Top is on its own branch, `windows-guests`, in
[arkenoi/qubes-top](https://github.com/arkenoi/qubes-top).

## Licence

MIT for this project's own files; see [THIRD-PARTY.md](THIRD-PARTY.md) for the
panel (GPL-3.0), icons, font and qubes-top.
