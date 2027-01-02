# Trial kit: the CDE panel in dom0's Plasma session

For Qubes 4.3's dom0 (Fedora 41) with KDE Plasma on Wayland. No package is installed and nothing needs the network.

    ./cde-panel check      # changes nothing outside this folder
    ./cde-panel try        # five minutes, then everything goes back by itself; `try 900` for a quarter of an hour
    ./cde-panel keep       # no more clock: until you log out, restart or quit the panel
    ./cde-panel back       # go back now
    ./cde-panel log        # what the panel, its helper and the guard wrote

Run it as dom0's user from a terminal. It asks for sudo only to start and stop the guard. After a restart you have Plasma's panel,
whatever happened before. If you restart while the panel is kept, its files and the added workspaces are still there then: run `cde-panel back` once.

## What happens
- Plasma's panel and desktop (the service `plasma-plasmashell`) and its tray helper stop. None of their settings is touched; going back starts them again.
- The panel gets its own folders in your home folder. Going back moves them into one folder, `~/.local/share/cde-panel-old-DATE`. The kit
  deletes nothing; that folder (about 15 MB) is yours to delete. Empty folders that the panel made may stay.
- CDE has six workspaces. Missing ones are added, and taken out again on the way back; windows on them move to another one.
- The Qubes widgets restart twice, to take CDE's icons and to give them back.
- The guard, `cde-panel-guard`, is a system service that runs as you and doesn't depend on the session. It goes back when the time is over and when the
  panel or KWin ends, for any reason. If KWin crashes, the windows of all qubes and the tray icons are gone until the next login, as always with KWin.

## Rights, and how programs start
The panel runs as your dom0 user, like Plasma's panel, never as root. Programs in qubes start through Qubes' own menu entries
(`qvm-run -q -a --service -- QUBE qubes.StartApp+PROGRAM`, by `gtk-launch`), so Qubes' policy and labels apply as before. Only the CPU meter
(`xentop`) and the Qubes menu (`qubesadmin`, the list of qubes) ask the system for more, as Qubes' own tools do.

## Where the things of Plasma's panel are now
| | |
|---|---|
| Qubes menu | the blue Qubes button's drawer: apps, templates, service qubes, tools, and Qubes' own menu. Alt+F1 and the Meta key do nothing |
| domains, devices, disk space, updates, clipboard icons | the panel's tray, left of the workspaces; lq-tray's icons too |
| notifications | small CDE windows in the upper right corner; a click closes one, urgent ones have a warning sign and stay. One from a qube has a border in the colour of its label, as Qubes' notification proxy names it. No list of old ones |
| battery | an icon in the tray; a click opens KDE's power settings |
| list of windows, pager | the workspace buttons: hover for the preview with its windows; all windows: the button in the panel's upper left corner, Window List |
| clock, calendar, keyboard layout, lock, log out | in the panel |
| volume | the volume keys; the mixer's button if dom0 has one. No icon, no display on the screen |

Qubes' clipboard (Ctrl+Shift+C and V) doesn't need Plasma's panel.

## Missing or dead on KDE
- Plasma's clipboard history, its "on screen display" for volume and brightness, KDE's shortcuts that belong to its panel, desktop icons.
- dom0's own windows that run on Wayland aren't in the panel's lists and previews: those open before the trial, and those started with KRunner. What the
  panel itself starts is listed. Windows of qubes and disposables are all listed.
- Tray icons of programs that know only KDE's way (StatusNotifier) don't appear. Qubes' widgets and lq-tray use the other way and do.
- Colours, fonts and window frames of dom0's programs stay KDE's in this trial. The panel's settings for Xfce (window decorations, GTK theme) do nothing.
- With a display scale other than 100 % the panel may look soft.
