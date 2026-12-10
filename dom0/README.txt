CDE / Motif panel + theme for Qubes OS 4.3 dom0
================================================

Copy into dom0 (run in dom0, replace QUBE with the qube holding the file):
    qvm-run --pass-io QUBE 'cat cde-qubes43-dom0.tar.gz' > ~/cde-qubes43-dom0.tar.gz
    tar xzf ~/cde-qubes43-dom0.tar.gz -C ~ && cd ~/cde-qubes43-dom0
    ./install-dom0.sh            # full CDE look
    ./install-dom0.sh --help     # options

What the PANEL changes (on first start and every palette change), and the switch to keep yours:
    GTK theme, icon theme (NsCDE), cursor theme, GTK font,
    ~/.config/gtk-3.0|4.0/gtk.css .......................... --no-gtk
    window decorations, title font, button layout,
    window placement=center, dialogs without header bars .... --cde-windows (default: stock Qubes window borders)
    per-workspace wallpapers ................................ --no-wallpaper
  The panel also has an "environment" setting in its palette dialog; choosing
  non-xfce there turns all three off.

The installer itself only installs packages via qubes-dom0-update, copies files into
$HOME and backs up your current settings (once, at the first install) to
~/.local/share/cde-qubes/backup.

Undo:  ~/.local/share/cde-qubes/uninstall-dom0.sh
  stops the panel, restores theme/font/decoration/wallpaper settings and gtk.css from
  the backup, removes everything it installed. Packages stay installed.

Update or change options: ./install-dom0.sh [--no-...]   (theme files are updated, your
                          panel settings and the first-run backup are kept;
                          --force also resets the panel settings)

Qubes label colours: KEPT. This bundle patches the panel to write its window
decorations as XPM, the only format Qubes' xfwm4 recolours per qube label (upstream
writes PNG, which would make every qube's frame identical). dom0 windows are not
tinted and use the palette's own colours, so pick a palette whose active colour
doesn't look like one of your qube labels (the default Broica's is orange).
xfce4-panel is not replaced; keep it (the Qubes tray lives there) or set it to autohide.

Terminal frame and the cde-decor module
---------------------------------------
The CDE frame around xfce4-terminal follows the terminal's "Window Borders"
setting. GTK themes can't see that setting, so the installer adds a tiny GTK 3
module (cde-decor/libcde-decor.so, source cde-decor/cde-decor.c, ~50 lines)
to ~/.local/lib/cde-qubes and lists it in xsettings /Gtk/Modules. GTK loads it
into every GTK 3 program, but it does something only in xfce4-terminal: it adds
a style class to the terminal's bordered windows. In every other program it
returns at once. --no-gtk skips it; uninstall removes it.

Qt apps (Qube Manager, Global Config, ...)
------------------------------------------
Qubes' own tools are Qt 6 apps. The installer adds three variables to
~/.xprofile (between "# CDE-QT-BEGIN" and "# CDE-QT-END") so they use the GTK
theme's fonts and icons, exact CDE colours from ~/.config/cde-qubes/qt-palette.json
(rewritten by the panel whenever its palette changes) and Qt's bevelled
"Windows" style. Log out and in to apply. --no-qt skips it; uninstall removes it.

Qubes button (leftmost)
-----------------------
The leftmost panel slot is a Qubes button (blue Qubes logo): click it for Qube
Manager. Its drawer holds Apps, Templates, Service qubes and System tools; hover
or click one and the Qubes menu opens right out of the drawer (qube > its apps +
Qube Settings), built live from the Qubes Admin API with the same rules as the
Qubes app menu (scripts/QubesMenu.py, Drawer.py). Moving the pointer to another
of those entries switches menus. Picking an app starts it and closes the drawer.
Drawer tooltips show each entry's description (its command only if it has none).
App items in those Qubes menus work like drawer entries: drag one onto a drawer or a
panel button (the open menus get out of the way while dragging, so a button under
them can be reached), or right-click it for Run / Copy / Add to Drawer. Drawer entries have
Copy and Paste on their right-click menu (Paste adds the copied app to that drawer), and
they and the drawer's edge have Add Application (the same folders as a button's Choose
Application, CDE Apps first).
Drop an app anywhere on an open drawer to add it. CDE's "Install Icon" (opens the app
finder and keeps the drawer open, to drag apps in) is off by default: right-click a
drawer entry, the drawer's edge or its panel arrow for Add / Remove Install Icon (saved
per drawer). An empty drawer shows it until something is added.
Right-click a panel button for its own items: Choose Application (pick its app from
CDE Apps or the Qubes menus: Apps / Templates / Service qubes / System tools), New (an empty button
after it), Move, Show empty, Delete button; a drawer arrow for its drawer items; a
workspace button for its workspace. Restart and Quit are on the panel itself: its
handles, edges and the left handle's panel menu. Button changes are saved automatically.
Xfce's keyboard shortcuts keep working while a panel menu is open (they used to be
swallowed by the menu): Ctrl, Alt or Super closes the menu so the shortcut goes
through; Print, media keys and other bare-key shortcuts close it and are passed on
(scripts/PopupKeys.py).
Reinstalling over an older version moves the Qubes entries out of the volume
drawer. Running qubes are marked with a dot; with Qubes' menu setting "Show running
qubes at the top" (Menu Settings) they are also listed first, as in the Qubes menu.

Workspace preview
-----------------
Rest the pointer on a workspace button for a second: a small box shows that
workspace as a scaled-down screen with each window at its real place and size,
title bar in the qube's label colour ("[qube] title"), app icon, and a list of
minimized windows. Only window positions, titles, icons and Qubes labels are read,
never window contents (scripts/WorkspacePreview.py).
Click the button of the workspace you are already on for its window switcher: the
same preview with one button per window under it, like the Xfce panel's window
buttons stood on end (qube colour, icon, "[qube] title"; the active window pressed
in, minimized ones in parentheses). Click: activate (the active one: minimize);
middle click: close; right click: Minimize/Restore, Maximize, Close. A window's
rectangle in the preview can be clicked too (scripts/WindowList.py).
Right-click a workspace button to rename the workspace (xfwm4's workspace names
follow), pick its colour set (the button and its wallpaper take it), its wallpaper,
or tick its "Favorite qubes" (scripts/WorkspaceMenu.py, Favorites.py).
A workspace with a primary favorite qube takes that qube's label colour as a muted
tone of its colour set: the label's hue, the colour set's lightness (so text stays
readable), much less colourful than the label itself; a black or gray label makes it a
slate version instead. Workspaces without a favorite whose colours are alike (the
default gives workspaces 5 and up the same colour set) are turned apart a little round
the colour wheel. Panel config: workspacetint (0.25; 0 = off), workspacespread
(True). The label colours are remembered, so the workspaces start in their colours
before qubesd answers (scripts/WorkspaceColors.py).

Favorite qubes: each workspace can have a list of favorite qubes, kept in the
order you tick them. The first is the workspace's primary qube: starred and bold
in the dialog ("Make primary" moves another one to the front), named in the
workspace menu. On that workspace the panel's file manager, terminal, web browser,
email client and calendar buttons (the calendar is the date button) start
the primary qube's app instead of their own; such a button carries a corner in
the qube's label colour and names the qube in its tooltip. The qube is the one of
the workspace shown when you click. Their drawers list the app of every favorite
qube, primary first and starred, above their own entries (the same entry twice is
shown once); these entries are not saved into the drawer. On a workspace without
favorites the web browser button (and the top of its drawer) starts the browser
in a new disposable of the default disposable template (dom0's default_dispvm,
which defaults to qubes-prefs default_dispvm), marked in its label colour; a
browser launcher you pinned to a qube's own app keeps it, and the other buttons
keep their own apps there. If the primary qube has no app for a
button, that button starts nothing on that workspace and says so (it never falls
back to its own app, which could be dom0's or another qube's). Label colours,
templates and disposable settings are re-read every minute. Launchers pinned to
one qube's app are left alone.
Any launcher can be made one of these five buttons: Choose Application > CDE Apps
lists them first (Web browser, Email client, File manager, Terminal, Calendar), then the panel's
other own entries (Help, Settings, Appfinder, Printer, the Qubes button and Qubes
menus, Qubes Top). Such a button keeps its kind whatever drawer it has. The Web
browser entry has no app of its own (dom0 has no browser): it always starts the
favorite qube's browser or the disposable one, else nothing. The Email client has
none either, and no disposable (it needs its account): without favorites it starts
nothing and says so. Without favorites the Terminal runs xfce4-terminal in dom0 and
the File manager its own command (thunar). Added to a drawer (Add Application > CDE
Apps), these entries do the same as the button: a drawer can hold the Web browser or
the Email client, and the entry's tooltip says which qube it starts on this workspace.
The app is the same one as the button's own if the qube has it, else Qubes'
"Open File Manager" / "Run Terminal" (in every Qubes template), else an app of the
kind (Categories), those in the qube's menu first - from the app lists Qubes keeps
in dom0 (~/.local/share/qubes-appmenus), including apps not in the qube's menu.
A disposable template set to open its apps in disposables (appmenus-dispvm, as
in the Qubes menu) starts a new disposable. Entries Qubes has no menu file for are
written to ~/.local/share/cde-qubes/favorites (icons tinted in the label colour
by Qubes' own converter).
Existing favorite lists were saved in alphabetical order: the first of them is
now that workspace's primary qube; reorder with "Make primary".

Launcher icons on the panel are shown in grey, as in CDE - except a qube's: an app
from a qube's menu, or a qube-type icon, keeps its label colour.

The Qubes tools follow the palette: Global Config, Create New Qube, Policy Editor,
the Updater and the devices widget's dialogs (GTK) get their own colours remapped to the CDE colour
sets through ~/.config/gtk-3.0/gtk.css (they would otherwise switch to their dark
scheme with white-on-blue palettes); Qube Manager, Qube Settings, Backup, Restore and
the Template Manager (Qt) take the CDE palette via ~/.xprofile. Qube names keep their label
hue, drawn in Qubes' own light-scheme label colours on a light plate (in both of
their schemes the names were barely readable on CDE colours). Qube Manager's blue "confirm" buttons are set in its own code and stay.

Icons: the Qubes tools (Qube Manager, Backup, Restore, Template Manager and
Switcher, Update, Global Config, Create New Qube, Policy Editor), the Qubes menu's
sections, Qubes Top and every qube class (app, disposable, template, standalone,
service qube - in all eight labels, in the exact Qubes label colours) have CDE-style
icons in the panel, its drawers and the Qubes menu (scripts/QubesIcons.py, icons in
scripts/CdePanel/xpm, generator in tools/cde-icons.py). dom0's terminal (Xfce
Terminal, Terminal Emulator, XTerm, Qubes' Run Terminal) shows CDE's own terminal
icon, the computer with a text screen and keyboard (cdemotif-terminal, taken from
the bundled NsCDE icon theme, GPL-3.0). A qube's terminal keeps its own icon.
Qubes' own windows keep their icons: these are new names, no system icon is replaced.
The one exception is the Qubes widgets' tray icons (domains, devices, disk space and
its warning, updates and its red warning, clipboard): the widgets ask the icon theme
for their icon by name, so CDE versions (22x22 pixel art drawn for the tray, without
the drop shadow of the larger CDE icons; also 24, 48 and SVG) are installed under those names in ~/.local/share/icons/hicolor, which GTK
searches first (icons/tray, generator tools/cde-tray-icons.py). The installer
restarts running widgets so they pick them up; uninstall removes exactly these files.
A qube's own tray icons are never replaced.

Keyboard layout
---------------
Right of the pager, mirroring the lock and pin on its left: the flag of the active
keyboard layout level with the lock, EXIT level with the pin, the busy light between
(scripts/PagerColumn.py). The layouts are the X server's, as set in Xfce Keyboard
settings > Layout. Click or wheel on the flag: next / previous layout; right click:
all layouts and Keyboard settings. Flags come from xfce4-xkb-plugin when installed,
else are drawn for common layouts, else the layout code is shown
(scripts/KbdLayout.py). kbdflag: false in ~/.config/CdePanel/config hides it.
The lock button runs xfce4-screensaver-command --lock (xflock4 does not lock a Qubes
dom0 session; an update replaces a saved xflock4, a custom command is kept).

Wallpapers
----------
Each workspace's wallpaper is drawn in its own colour set, its main colour being the
one picked for the workspace (as on its button and in the Color menu): Gradient
(default; an ordered dither from that colour at the top through its select and shadow
shades, made pixel for pixel at screen size), or a CDE pixmap backdrop (Flat, Paver,
Lattice, LatticeBig, WaterDrops in the workspace menu, every one in the Style
Manager; recoloured a shade or two lighter than CDE did, so that their field is the
workspace colour, not its shadow), or any image file
in dom0 via Wallpaper > Image file... (zoomed to fill, not recoloured; a .pm/.xpm CDE
pixmap is recoloured like the built-in ones). Over it, the Qubes logo of the stock
"Qubes Steel" wallpaper in the same colours: solid Q with a soft shadow, translucent
cubes. The logo is read from dom0's own qubes-artwork files
(/usr/share/wallpapers/Qubes_Steel), nothing is shipped; without them there is no
logo. Wallpaper > Qubes logo turns it off per workspace. An update moves the old
default mix of backdrops to Gradient once (a mix you picked is kept). Images from a
qube must be copied to dom0 first (qvm-run --pass-io), and dom0 then decodes them -
only use pictures you trust.
Off entirely with --no-wallpaper (scripts/QubesWallpaper.py, ThemeBackdrops.py).

Running windows in menus and drawers
------------------------------------
An app that has windows open shows them to its right: in the Qubes menus the item
gets a count and an arrow ("Firefox  3 >"), and resting the pointer on a drawer
entry for half a second opens the same list. Each row: qube colour, icon, title,
its workspace ("WS 2", "WS 3 - min" when minimized). Click a row to switch to its
workspace, restore and raise it; right-click for Show/Minimize/Maximize/Close. The
last row is New Window (New Disposable for a disposable template), and clicking
the item or drawer entry itself still starts a new one, as before.
Qube-aware: windows are listed only under their own qube's entries. Under a
disposable template's apps you see the windows of the disposables started from
it, and a running disposable's own submenu lists its windows. The qube of a window
is exact (Qubes' GUI daemon sets it; a qube cannot fake it). Which app in the
qube it belongs to is a best match of the window class against the menu entry
(no qube can make its windows appear under another qube); a window that matches
no entry is listed under "Other windows" at the end of its qube's submenu, so
none is ever hidden. dom0 apps (System tools, drawer entries) work the same way.
(scripts/WinTasks.py, QubesMenu.py, Drawer.py)

GTK theme in dom0
-----------------
The panel keeps the GTK theme (palette colours, Charis SIL), NsCDE icons, the
classic X cursor ("cde") and the Qt palette in sync with its settings. Window
decorations stay the stock Qubes (Mofit) ones unless you install with
--cde-windows: the panel only touches what its config enables.
--no-gtk: the panel leaves all of that alone and the installer restores your
original theme, icons, cursor and ~/.config/gtk-*/gtk.css.

Tray icons in the CDE panel
---------------------------
By default the CDE panel is the system tray: tray icons (Qubes widgets, icons
from qubes) sit in a sunken box left of the workspace switcher, as many rows as
the panel height allows, one more column per icon, on the panel colour. Qube
tray icons arrive on the white holder the Qubes agent gives them; the panel hides
the real icon window (X Composite, it still gets the clicks) and draws the icon
without the white: pure white (the holder, and holes or white fill inside the icon)
becomes transparent and every other pixel is un-blended from white, so lines keep an
even label colour and edges stay smooth; light areas deep inside an icon keep most of
their opacity, so a light body doesn't turn see-through. Without Composite it
falls back to a white well. dom0 icons (GTK, Qt) are drawn with real transparency
(the tray offers them a 32-bit visual), so an icon's own white and light grey stay.
Grey icons that would vanish into the panel colour (the stock Qubes widget icons
are mid-grey line drawings) are redrawn light on dark panels and dark on light
ones; icons drawn in both light and dark (like the CDE ones) are left alone. Qube
icons are never redrawn this way: they keep Qubes' label tint, so a qube can't
imitate dom0's widgets. Hovering a qube's icon shows a tooltip naming the qube
("[work] thunderbird"; the name comes from Qubes' GUI daemon, not from the qube). A qube
can dock at most 8 icons (32 from all qubes), and the tray takes at most a
quarter of the screen width. Every icon is sized to fit, as in Xfce. Qubes colours qube icons
itself (trayicon_mode) before they reach any tray, so they look exactly as
before. The tray plugin comes off the Xfce panel; with a single Xfce panel it is
auto-hidden and quit at every login (so the clock, sound and other Xfce panel
plugins go with it; the CDE panel has its own clock and volume button, and the
power manager shows its own battery icon in the tray).
Icons that were in the Xfce tray when you install may be gone until their app
restarts: log out and back in once.
If the panel crashes, its icons fall back to the desktop as small windows and
return when it restarts.
Left-clicking an icon whose app has a window open takes you to that window: to
its workspace, in front, focused (also when it was minimised). The app gets the
click as before. The window is found by qube (_QUBES_VMNAME, never another
qube's) and app class (WM_CLASS "<qube>:<class>", which Qubes sets on the icon
and the windows alike); an icon that has only Qubes' default class (the qube
name) is left to its app, and the panel log says so. Nothing extra happens when the
window is already in front where you are (the app may hide it), or when the icon
opens a menu. An app that hides its window while that window is on another
workspace leaves it behind as a ghost (Qubes never tells the window manager);
if the window does not appear after the switch, the panel goes back to the
workspace you clicked on. Right and middle clicks are unchanged.
--xfce-traybox instead keeps a small Xfce panel (tray, clock, sound...) in the
top-right corner; --no-traybox leaves the Xfce panel alone. Your original Xfce
panel config is saved once (backup/xfce4-panel.xml) and uninstall-dom0.sh
restores it.

Panel corner buttons
--------------------
Top left: the panel's window menu (Minimize/Restore, Window List, Settings, Help,
Restart Panel, Quit Panel). Top right: minimize the panel to a thin strip along
the bottom edge, as wide as the panel, with the tray icons as a one-row bump in
the middle and the keyboard layout flag at the bump's right end (it works as on the
panel: click or wheel for the next layout, right click for all); the strip's right end (triangle) restores the panel, its left end
opens the same menu. Resting the pointer on the strip unfolds the panel for a
peek; it folds back 10 s after the pointer leaves it, unless the push-pin under
the lock is stuck in (click it: it stands upright; lying on its side = unpinned; the triangle
unfolds it for good). The strip reserves its own 8 pixels; the bump sits over
windows (scripts/PanelStrip.py). Folding is animated with the frame intact: the panel
folds down into the strip, then the tray bump slides up out of it (and back), 0.3 s.

CPU meter and Qubes Top
-----------------------
Just before the mixer the panel shows a CPU meter: the qube using most CPU right
now (xentop, load per vCPU), in its label colour.
A qube's device-model stubdomain ("<qube>-dm") counts towards that qube.
Three styles, switched with a right-click (Style > Graph / Dial / LEDs; saved):
a history graph, a dial, or LEDs. The tooltip lists the top three. A click opens
Qubes Top, a top-style monitor for every qube (github.com/renehoj/qubes-top,
restyled for this desktop: palette colours, bevels, Charis SIL, Qubes label
colours, a normal window frame; see qubes-top/CDE-CHANGES.txt). It is installed
to ~/.local/share/cde-qubes/qubes-top and also sits in the Qubes drawer.
qubes-top comes from the fork github.com/arkenoi/qubes-top (branch cde); the
upstream repository has no licence file.
The installer adds the meter once; after Remove from Panel a reinstall leaves it
out (--force resets the panel layout and adds it again).

dom0 window frames
------------------
With the stock (Mofit) decorations, dom0's own window frames take the palette's
hue (active window: colour set 1, inactive: set 2, as CDE frames), following
palette changes. Qube windows are not affected at all: Qubes paints their frames
from the label colour and the theme's lightness, and the lightness is kept
exactly as the running xfwm4 takes it from the GTK theme (it keeps the GTK colours
it started with until the next login; the panel keeps a copy of those in
~/.cache/cde-qubes/xfwm-gtk). Right after installing in a running session the
qube frames can be a shade off until you log out and in. The panel writes the
recoloured theme as ~/.themes/Mofit-cde (and -cde1, alternating so xfwm4
reloads). If you pick another window theme yourself (Window Manager settings),
the panel leaves it alone. Works with --no-gtk too (then at the lightness of
your own GTK theme). --stock-frames keeps the stock colours; uninstall restores
the original theme.
