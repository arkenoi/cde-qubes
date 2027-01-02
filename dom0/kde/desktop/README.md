# The CDE look for dom0's Plasma session, as one installation

For Qubes 4.3's dom0 (Fedora 41) with KDE Plasma on Wayland. On Xfce use `dom0/install-dom0.sh`.

    ./cde-desktop check      # changes nothing outside this folder
    ./cde-desktop install    # puts it in place and switches it on, now and at every login

After that, `~/.local/share/cde-desktop/cde-desktop` has

    off       KDE's own look and your settings from before; the files stay
    on        and back to CDE
    remove    off, and all its files are moved into ~/.local/share/cde-desktop-old-DATE, which you may delete
    status    what is on, and why not if something isn't
    log       what the panel and its helper wrote

Run it as dom0's user. It asks for sudo for one file, the frame's plugin in KWin's folder. No package is installed, nothing needs the
network, nothing of Plasma is changed or removed. End the two trials first (`cde-panel back`, `cde-frame back`).

## What it covers

| | |
|---|---|
| window frames | the Motif frame (`../frame`), qubes' windows in their label's colour, dom0's own in CDE's blue-grey whatever the palette |
| panel | the CDE panel (`../panel`) in place of Plasma's, with the Qubes menu, tray, notifications, battery, six workspaces |
| colours | the panel's palette for KDE, Qt and GTK programs: window, buttons, lists, selection, links. They follow when the palette changes |
| Qt and KDE programs | Qt's own bevelled "Windows" style, the nearest to Motif; System Settings shows the colours as "CDE" |
| GTK programs | the CDE theme for GTK 3, the colours for GTK 4 |
| fonts | Charis SIL, and the size set in the panel's settings |
| icons | NsCDE's, and CDE versions of the Qubes widgets' |
| pointers | the X server's own ones, as on CDE, made into a theme (`../pointers`) because a Wayland session has none |
| wallpapers | CDE's backdrops, one for each workspace |

## What stays KDE's

- The lock screen, the login screen and the picture during login.
- Programs drawn with Qt Quick, such as System Settings: they take the colours and the font, not the bevels.
- Alt+Tab's list of windows, KRunner (Alt+Space) and KDE's shortcuts, except those of Plasma's panel, which do nothing.
- Not there: a display on the screen for volume and brightness, KDE's clipboard history, icons on the desktop, tray icons of programs that
  know only KDE's way. More on the panel in `../panel/README.md`.

## When something goes wrong

- **The panel** is started again when it ends by a fault. At the third time in a minute, or when you quit it, everything goes back to KDE's look, with a message.
- **The frame** is a plugin for exactly one version of KWin. Before each login its version is compared; if it isn't the right one, or if KWin ended
  within seconds of the last login with the frame, you get KDE's frame and a message, and the rest stays CDE's. An update of Plasma in dom0 therefore
  needs a new build of the plugin (`../build.sh`).
- **Qubes' preview with virtio-gpu** (its dom0 is PVH): the frame is on there only while the windows of every virtio-gpu qube come through `../label-frame`, by a service
  named `label-frames` that calls `cde-desktop recheck` when such a qube starts or ends. Otherwise you get KDE's frame and a message. The rest is on.
- **No session at all**: log in on a text console (Ctrl+Alt+F3) and run `~/.local/share/cde-desktop/cde-desktop off`.

Going back restores your values, not the whole files, in `kwinrc`, `kdeglobals` and `kcminputrc`, so what you changed there meanwhile stays. The files that KDE
writes by itself from those (`gtkrc`, `gtk-3.0` and `gtk-4.0` without bookmarks, `xsettingsd.conf`, `Trolltech.conf`) come back as whole copies. Empty folders may stay, and KDE
may have added lines of its own, for shortcuts for example, as it does at every login.

## Build and test

`../build.sh OUT` makes the trial kits and this one in `OUT/cde-desktop`, in containers of Fedora 41. `test/install.sh` runs a whole Plasma
session by systemd: install, log in, a crash of the panel and of KWin, a KWin of another version, off, on, remove, and compares the settings with those from before.
The kit isn't published as a file: Qubes Top, which is in it, has no licence.
