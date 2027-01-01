# Trying the Motif frame in dom0's KDE

For KWin 6.4.4 on Fedora 41 (Qubes 4.3). Needs no packages and no network; about 100 KB. Four files:
`cde-frame` (the script), `org.kde.cdeframe.so` (the plugin), `SHA256SUMS`, `KWIN-VERSION`.
Copy the folder into dom0's home, then, as dom0's user and not as root:

    ./cde-frame check       # is everything there? changes nothing
    ./cde-frame try         # on; goes back by itself after 2 minutes (try 600: after 10)
    ./cde-frame keep        # stop that clock: on until you log out or restart
    ./cde-frame back        # off, and everything removed

Keep the first trial at 2 minutes: if KWin should hang, that is how long the hang lasts.

It works from ssh too. `check` refuses another KWin version, a changed plugin file, and a system without Breeze. `try` changes
no setting before the guard (below) runs and has shown that it can reach KWin.
What `try` changes: the plugin in `/run/cde-frame`, a link to it in `/usr/lib64/qt6/plugins/org.kde.kdecoration3`, five lines
in `~/.config/kwinrc`, and two in `~/.config/kdeglobals` (they give dom0's own windows CDE's blue-grey). The old lines wait in
`~/.cde-frame-old-settings`, and `back` puts them back; a line that wasn't there is taken out again. Windows may end up a few pixels smaller after switching.

## If it goes wrong

The plugin runs inside KWin. If it crashes, KWin crashes, and on Wayland every window of the session goes with it: the windows
of all qubes, and the tray icons (lq-tray). They are gone until the next login. The qubes and the programs in them keep running,
but don't count on it: **save your work first.**

1. By itself: a guard outside the session (`cde-frame-guard`, a system service) switches back as soon as KWin ends, and when the
   time is over. If KWin hangs, the guard ends it when the time is over. KDE then starts KWin again, with Breeze.
   Log out and in to get the qubes' windows and the tray icons back.
2. From a text console: Ctrl+Alt+F3, log in as dom0's user, `./cde-frame back`, then Ctrl+Alt+F1 or F2. From ssh the same.
3. Without any login: restart the machine. The plugin is only in `/run`, which is empty after a start, so KWin takes Breeze.
   `./cde-frame back` then tidies the settings (until then the buttons and dom0's colour are the trial's).

Logging out ends the trial too. After `keep`, the time no longer counts, so a hang is then yours to end, with 2 or 3.

## What to look at in your dom0

- [ ] Every label colour in use, with and without the focus: right colour, name readable, labels not confused with each other.
- [ ] dom0's own windows (System Settings, a dom0 terminal): blue-grey, no `[name]`, not to be taken for any qube's.
- [ ] Two qubes side by side, switching between them: is it clear which one has the focus?
- [ ] Maximize and back, minimize, double click on the title, double click on the menu button (closes).
- [ ] Resize by all four corners and edges; move by the title.
- [ ] Dialogs (save, print) of a qube: a frame in the qube's colour.
- [ ] Menus and tooltips of qubes: no title, only the thin coloured border that Qubes draws.
- [ ] Full screen (a video, F11) and back. Qubes allows it only where `gui-allow-fullscreen` is set.
- [ ] Windows of Windows qubes, of a disposable, and a qube started while the frame is on.
- [ ] A long title, a very narrow window, a second monitor and a scaled one, if there are any.
- [ ] Qubes' clipboard keys (Ctrl+Shift+C and V) and the qube menu still work.
- [ ] Afterwards `./cde-frame back`: everything as before.

Tested (`test/kit.sh`, Fedora 41 in a container with its systemd): on, back, time over, a crash, a hang, a restart, a guard that can't start, the refusals.
Tried in one real Qubes 4.3 dom0 with real qubes. Not tested: several monitors, scaling.
