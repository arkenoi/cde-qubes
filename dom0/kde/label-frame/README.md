# Frames in the label's colour around qubes' Wayland windows

On X11, Qubes' GUI daemon tells the window manager each window's label and qube, and KWin draws the title bar in that colour with `[qube]` in front of
the title. When a qube's windows come to dom0 as native Wayland windows, as in the virtio-gpu preview for Qubes, KWin treats them as windows that draw
their own title bar, and no window rule or KWin script changes that (tried with KWin 6.4.5).

`label-frame.py` is a small go-between for that case. In dom0, the program that shows a qube's windows connects to it instead of to KWin. What is
allowed passes, and for each window it asks KWin for a frame with the label's colour scheme, by the two public protocols for that
(`xdg-decoration` and KDE's `server-decoration-palette`), and puts `[qube] ` in front of the title.

```sh
label-frame.py --name work --scheme ~/.local/share/qubes-kde/red.colors --socket "$XDG_RUNTIME_DIR/frames-work" COMMAND...
```

starts COMMAND with `WAYLAND_DISPLAY` pointing at it, and ends with it. One process for each qube.

LABEL is the file's name; menus and the icon take its colour too.

## What it does, as Qubes' GUI daemon does on X11
- **Name and colour come from dom0's command line only.** A title `[dom0] x` is shown as `[work] [dom0] x`, and a program that asks for no frame gets one. The
  program's name becomes `work:name`, the icon is the lock in the label's colour. Titles are ASCII; `--utf8-titles` allows all letters, as `gui-allow-utf8-titles` does.
- **The frame goes around everything that the program draws** for a window: its surface, what it calls its shadow, every part that reaches out. Behind it all is
  black, so nothing of other windows shows through. A part that is only plain colour and reaches out is left out instead. What a program
  asks for a surface is kept here until the program commits it, and a part changes together with its window, so that what this program knows is what KWin shows.
- **Menus and other pop-ups** have no frame; they get a line of 2 pixels in the label's colour, lie wholly on the screen and don't fill it. A window that KWin gives no
  frame gets that line too.
- **Full screen**: a program that asks for it gets a maximized window with its frame, and hears that it has the full screen (`--full-screen` really gives it). The user
  can still choose it in KWin.
- **Mouse pointers** are KWin's own shapes, or pictures of at most 32 x 32 pixels that touch the place where the mouse points. Otherwise there's an arrow.
- **The clipboard is the qube's own.** Copying, and marking with the mouse, works between the programs of one qube; other qubes and dom0 have theirs. Dragging with the
  mouse from one window to another ends here.
- **Between qubes** it is Ctrl+Shift+C and Ctrl+Shift+V, also to and from qubes whose windows come by X11: the same files, lock and policy (`qubes.ClipboardPaste`) as
  Qubes' GUI daemon has, and the same message in the panel. Only the keys that KWin reports count, the program doesn't hear of them, and after pasting, the clipboard
  between qubes is empty. Text only, no pictures. `--copy-keys`, `--paste-keys` and `--clipboard-size` take what Qubes' settings for the GUI daemon say.
- **Only the interfaces in PASS are offered**, everything else isn't: no palettes, panels, lock screens, window icons, pictures of the screen, input methods, tablets. A
  program that asks for them all the same is disconnected.
- **Limits**: a window is at most 16384 x 6144 pixels, a qube has at most 64 connections and a fixed share of memory, objects and pixels.
- If KWin offers no such frames, or something can't be understood, the connection is closed: no window rather than one without its label.

It is code in dom0 that reads what comes from the program showing the qube's windows: about 1400 lines of Python without other modules, as the user, like that program
itself, each connection in a process of its own. It protects against what comes from the qube. It can't protect against that other program in dom0 once somebody has
taken it over, because that runs as the same user. And it relies on dom0 having started it for the right qube. The label is read at the start, so a changed label needs
a restart of the qube. When it ends, the windows that went through it end too.

## Title bars and shadows inside the frame
Programs that ask who draws the title bar (GTK 3 and 4, Qt, KDE's) can be told in the qube that they needn't:

```sh
label-frame.py --answer --socket "$XDG_RUNTIME_DIR/answers" COMMAND...
```

Nothing in dom0 relies on this; it's only for looks. Programs that build their tools into the title bar (a header bar, as GNOME's do) keep that bar inside the frame, as on X11.
`gtk3.css` and `gtk4.css`, added to the qube's `~/.config/gtk-3.0/gtk.css` and `gtk-4.0/gtk.css`, take away the empty rim that GTK keeps for the shadows of
such windows and of menus. `firefox-menus.js` does the same for Firefox's menus: copy it to `/etc/firefox/defaults/pref/label-frame.js` in
the template. `no-shadow.py`, in place of `label-frame.py --answer` and with the same options, does it for programs that draw their own title bar and shadow and have no such
setting, Chromium for one: their windows hear that they are tiled, and of windows and menus only the part goes on that the program itself calls its window.
It needs `label-frame.py` and the table of interfaces beside it, and runs in the qube only.

## Build and test
`build.sh OUT` makes the table of Wayland's interfaces from Fedora's packages. `test/run.sh KIT OUT` opens windows of GTK 3, GTK 4 and Qt as four qubes under a KWin of
its own and looks at frames, colours on the screen, titles, sizes, menus, full screen, what is offered, nonsense, parts outside of a window, and the end.
`test/copy.sh KIT OUT` copies and pastes within a qube and looks that nothing arrives in another one. `test/between.sh KIT OUT` presses Ctrl+Shift+C and V in the
windows of two qubes, with a stand-in for Qubes' policy; it makes `/run/qubes`, so it is for a container only. `test/shadow.sh KIT OUT CHROMIUM` looks at
Chromium's window and menu, and that clicks hit. `test/menus.sh KIT OUT` looks that the menus of GTK and Firefox have no black
edge with these settings. GitHub runs all of them on Fedora 41 for every change.

State: new, used with KWin 6.4. `../desktop` switches its own window frame on with virtio-gpu only while every such qube comes through here.
