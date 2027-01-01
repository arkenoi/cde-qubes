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

LABEL is the file's name; menus and the icon take its colour too.

## What it does, as Qubes' GUI daemon does on X11
- **Name and colour come from dom0's command line only.** A title, program name or request from the qube can't change them: a title `[dom0] x` is shown as
  `[work] [dom0] x`, and a program that asks for no frame gets one. The program's name becomes `work:name`, the icon is the lock in the label's colour.
- **The frame goes around everything that the program draws**, also around what it calls its shadow.
- **Menus and other pop-ups** have no frame; they get a line of 2 pixels in the label's colour. So does whatever is dragged, and any part of a window that reaches
  out of it, such as over the title bar.
- **Full screen** hides the frame, so a program that asks for it is maximized instead (`--full-screen` allows it). The user can still choose it in KWin.
- **Only harmless interfaces are offered** (the list PASS in the file). What could show something without a mark, or change one, isn't: KDE's palettes, panels (layer shell, Plasma's shell), lock
  screens, window icons, pictures of the screen, input methods. A program that asks for them all the same is disconnected.
- If KWin offers no such frames, or something can't be understood, the connection is closed: no window rather than one without its label.

It is code in dom0 that reads what comes from the program showing the qube's windows: about 500 lines of Python without other modules, as the user, like that
program itself, each connection in a process of its own. It relies on dom0 having started that program for the right qube. Not looked at: what a mouse pointer up to
128 pixels shows. The label is read at the start, so a changed label needs a restart of the qube.

## Title bars and shadows inside the frame
Programs that ask who draws the title bar (GTK 3 and 4, Qt, KDE's) can be told in the qube that they needn't:

```sh
label-frame.py --answer --socket "$XDG_RUNTIME_DIR/answers" COMMAND...
```

Nothing in dom0 relies on this; it's only for looks. Programs that build their tools into the title bar (a header bar, as GNOME's do) keep that bar inside the frame, as on X11.
`gtk3.css` and `gtk4.css`, added to the qube's `~/.config/gtk-3.0/gtk.css` and `gtk-4.0/gtk.css`, take away the empty rim that GTK keeps for the shadows of
such windows and of menus. Programs that bring a shadow of their own, without GTK, keep that rim inside the frame.

## Build and test
`build.sh OUT` makes the table of Wayland's interfaces from Fedora's packages. `test/run.sh KIT OUT` opens windows of GTK 3, GTK 4 and Qt as four qubes under a KWin of
its own and looks at frames, colours on the screen, titles, sizes, menus, full screen, what is
offered, nonsense, a program that tries to draw outside its frame, and the end. GitHub runs it on Fedora 41 for every change.

State: a prototype. Not tried yet with the virtio-gpu preview itself, nor installed by `cde-desktop`.
