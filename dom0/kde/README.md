# The CDE look on KDE Plasma (Wayland)

For Qubes 4.3's dom0 (Fedora 41) with KDE Plasma on Wayland, in place of Xfce. One installer for the whole look, and two kits to
try its parts without installing anything. The Xfce installation isn't touched by any of this.

| Folder | What |
|---|---|
| `desktop/` | `cde-desktop`, the installer: frame, panel, colours, fonts, icons, pointers, wallpapers, at every login, with a way back ([README](desktop/README.md)) |
| `frame/` | Motif's window frame for KWin, in the colour of each qube's label: a plugin in C++, and `cde-frame` to try it ([README](frame/README.md)) |
| `label-frame/` | KWin's frame in the label's colour for qubes' native Wayland windows ([README](label-frame/README.md)) |
| `kwin/` | KWin 6.4.4 with three corrections, for the virtio-gpu preview only ([README](kwin/README.md)) |
| `panel/` | the CDE panel in place of Plasma's own panel, and `cde-panel` to try it ([README](panel/README.md)) |
| `session/` | Plasma itself beside Xfce, with the settings that Qubes needs, and a way back ([README](session/README.md)) |
| `pointers/` | the X server's own pointers as a theme for Wayland, and the script that made it |
| `tray-icons/` | WiFi, cable, Tor, VPN and sound icons for lq-tray of [Liteqube](https://github.com/arkenoi/liteqube) (its option `pictures=`), and their generator |

## State
The two trial kits were tried in the dom0 of one Qubes 4.3 laptop, with Plasma 6.4.4: frames, panel, Qubes menu and tray icons work. The installer and everything else is
tested in a Plasma session in containers (`frame/test/`, `panel/test/`, `desktop/test/`, by GitHub's workflows), with stand-ins for qubes' windows.
Not tried: several screens, a display scale other than 100 %.

The frame is built for one KWin version. Its `check` refuses any other, so after a Plasma update in dom0 it has to be built again.

## Build
In a qube with git and docker, never in dom0:

```sh
git submodule update --init && dom0/kde/build.sh ~/cde-kde
```

makes `~/cde-kde/cde-desktop`, the installation, and the trial kits `cde-frame` and `cde-panel`, each with its README and SHA256SUMS. Copy what you
want into dom0. The panel's kit and the installation have the Python modules that dom0 lacks, from Fedora 41's signed packages; what they are and their licences is in `python/PACKAGES` after unpacking. As with the
release tarballs, don't publish these two: they have Qubes Top in them, which has no licence.

## How the frame works
- It draws what Motif's window manager draws (mwm 2.3.8, the same family as CDE's dtwm) with CDE's border of 6 pixels: bevels, grooves, buttons, and the
  two shades computed from the colour as Motif does. Written anew; no code from Motif. `frame/test/compare.py` holds it against pictures of mwm
  (`frame/test/mwm/`), every pixel but the title's text, for all eight labels.
- The colour comes only from the palette that KWin reads from the file named by Qubes' GUI daemon (`_KDE_NET_WM_COLOR_SCHEME`, set in dom0 from the
  label). Nothing a qube controls (title, class, contents) is looked at. That holds for the X11 windows of Qubes 4.3; for qubes' windows that come as
  native Wayland windows it has to be checked first.
- Not as in Motif: the title is black or white, whichever reads better; a window without the focus has a paler tone of its own colour, because half as
  bright, as in Qubes' KDE palette, makes labels look alike; a close button can be switched on (`ButtonsOnRight=IAX`).
- The title is cut at its end, so the qube's name stays. KWin's "no borders" setting is ignored. If the plugin can't be loaded, KWin uses Breeze.
- Why not a theme without compiled code: Aurorae's picture themes ignore the window's palette, and its QML themes get the active title colour
  from dom0's kdeglobals, so every qube's active window would look the same.

## How the panel works
It runs as an X11 program through XWayland. What it has for KDE is in the submodule `dom0/cde`: `KdeSession.py` (wallpapers, lock, logout, keyboard),
`KdeServices.py` (notifications and the battery icon, which go away with Plasma's panel) and `ThemeKde.py` (colours and fonts of KDE's and GTK's
programs, and the way back; not used by the trial). `KdeWindows.py` asks KWin for the native Wayland windows (dom0's own KDE programs, and qubes' with virtio-gpu), which the X server doesn't know.
