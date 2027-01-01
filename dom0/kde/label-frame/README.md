# Frames in the label's colour around qubes' Wayland windows

On X11, Qubes' GUI daemon tells the window manager each window's label and qube, and KWin draws the title bar in that colour with `[qube]` in front of
the title. When a qube's windows come to dom0 as native Wayland windows, as in the virtio-gpu preview for Qubes, KWin treats them as windows that draw
their own title bar, and no window rule or KWin script changes that (tried with KWin 6.4.5).

`label-frame.py` is a small go-between for that case. In dom0, the program that shows a qube's windows connects to it instead of to KWin. Everything
passes unchanged, except that for each window it asks KWin for a frame with the label's colour scheme, by the two public protocols for that
(`xdg-decoration` and KDE's `server-decoration-palette`), and puts `[qube] ` in front of the title.

```sh
label-frame.py --name work --scheme ~/.local/share/qubes-kde/red.colors --socket "$XDG_RUNTIME_DIR/frames-work" COMMAND...
```

starts COMMAND with `WAYLAND_DISPLAY` pointing at it, and ends with it. One process for each qube.

## What it promises, and what not
- **Name and colour come from dom0's command line only.** A title, program name or request from the qube can't change them: a title `[dom0] x` is shown as
  `[work] [dom0] x`, and a program that asks for no frame gets one.
- If KWin offers no such frames, or something can't be understood, the connection is closed: no window rather than one without its label.
- It is code in dom0 that reads what comes from the program showing the qube's windows: about 300 lines of Python without other modules, each
  connection in a process of its own, as the user, like that program itself. Object numbers of its own can't be reached from outside.
- **Menus, tooltips and full screen have no frame**, as on X11, where the GUI daemon draws a thin line in the label's colour around them. So the program that
  shows the windows has to keep a thin band of its own.
- It relies on that program being told the right qube by dom0; it doesn't check that.

## Title bars inside the frame
Programs that ask who draws the title bar (Qt's, KDE's) can be told in the qube that they needn't:

```sh
label-frame.py --answer --socket "$XDG_RUNTIME_DIR/answers" COMMAND...
```

Nothing in dom0 relies on this; it's only for looks. Windows of GTK programs without a header bar of their own follow it too. Those that build their toolbar into the
title bar (Thunar 4.20, GNOME's programs) keep it inside the frame. The shadow that GTK 3 reserves room for, which shows as a thick band, goes away with this in
the qube's `~/.config/gtk-3.0/gtk.css`:

```css
decoration, decoration:backdrop { box-shadow: none; margin: 4px; border-radius: 0; }
```

## Build and test
`build.sh OUT` makes the table of Wayland's interfaces from Fedora's packages. `test/run.sh KIT OUT` opens windows of GTK 3, GTK 4 and Qt as four qubes under a KWin of
its own and looks at frames, colours on the screen, titles, sizes, menus, full screen, nonsense from a program, and the end. GitHub runs it on Fedora 41 for every change.

State: a prototype. Not tried yet with the virtio-gpu preview itself, nor installed by `cde-desktop`.
