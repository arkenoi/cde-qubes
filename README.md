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

That is for Xfce. The same look for KDE Plasma on Wayland has its own installer: see [dom0/kde](dom0/kde/README.md).

## Screenshots

Taken in the test sandbox, with made-up qubes (work, personal, vault, ...).

**The Qubes menu** opens from the leftmost panel button as a cascade: sections, each
qube (● = running) and its apps; an app with open windows lists them (and the
workspace they are on), so a click brings one forward.

![Qubes menu with running windows](docs/screenshots/qubes-menu-windows.png)

**A workspace's window switcher** (click the current workspace's button): a preview
in the qubes' label colours and one button per window.

![Window switcher](docs/screenshots/window-switcher.png)

**The Qubes drawer and icons**: CDE icons for the Qubes tools and for each class of
qube in each label colour.

![Qubes drawer](docs/screenshots/qubes-drawer.png) ![Qubes icons](docs/screenshots/icons.png)

**CDE Apps** (right-click a launcher > Choose Application, or a drawer > Add
Application): the panel's own entries. Web browser, Email client, File manager,
Terminal and Calendar follow the workspace's favorite qubes: the primary qube's
app, or for the browser a new disposable when the workspace has no favorites.

![CDE Apps menu](docs/screenshots/cde-apps-menu.png)

**Window frames keep the qubes' label colours** exactly (left: Qubes' own Mofit
theme, middle: CDE frames as upstream ships them, right: this project).

![Window frames in label colours](docs/screenshots/window-frames-labels.png)

**Wallpapers per workspace**, in the workspace's colour set, with the Qubes logo.

![Desktop with wallpapers](docs/screenshots/desktop-wallpapers.png)

**Workspace colours follow the favorite qube**: each workspace takes a muted tone
of its primary favorite qube's label colour (a black label gives slate), and
workspaces without a favorite are kept apart; buttons and wallpapers agree.

![Workspace colours](docs/screenshots/workspace-colours.png)

**Tray icons** for the Qubes widgets (domains, devices, disk space, updates,
clipboard), drawn for the panel's 22 px tray; shown at 3x and at actual size.

![Tray icons](docs/screenshots/tray-icons.png)

**CPU meter** (xentop; click for Qubes Top), in three styles: graph, dial, LEDs.

![CPU meter](docs/screenshots/cpu-meter.png)

**Keyboard layout flag** and its menu; **the panel folded into a strip** with the
tray and flag.

![Keyboard flag](docs/screenshots/keyboard-flag.png)
![Panel strip](docs/screenshots/panel-strip.png)

**Qubes' own tools** (Global Config, Updater, ...) in CDE colours.

![Qubes tools](docs/screenshots/qubes-tools.png)

**In the templates**: Firefox and Chromium (browser chrome and unstyled page
controls), Qt apps, Obsidian, and the Whonix tools' icons.

![Firefox](docs/screenshots/firefox.png)
![Chromium](docs/screenshots/chromium.png)
![Qt apps](docs/screenshots/qt-apps.png)
![Obsidian](obsidian/preview.png)
![Whonix icons](docs/screenshots/whonix-icons.png)

**Claws Mail** with its CDE icon theme (folders, message list) and a toolbar in the
manner of the Solaris CDE Mailer, and
**Orage**, the Xfce calendar, in CDE colours (day view, month and to-dos, event
list).

![Claws Mail](docs/screenshots/claws-mail.png)
![Orage](docs/screenshots/orage.png)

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
| `dom0/kde` | the CDE look on KDE Plasma (Wayland): installer, window frame for KWin, the panel, pointers, tray icons |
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
