# Plasma on Wayland beside Xfce

For the dom0 of Qubes 4.3. Xfce stays untouched, and the login screen goes on offering it first.

    ./plasma-beside look       only looks: screens, keyboard, lock, sleep, and what you have in Xfce that Plasma wouldn't
    ./plasma-beside install    in Xfce: downloads about 500 MB, installs Plasma, takes over those settings
    ./plasma-beside check      in Plasma, after the first login
    ./plasma-beside back       in Xfce: removes exactly the packages that came, and puts everything back

Run it as dom0's user in a terminal. After `install` and `back`, log out: the login manager then starts anew by itself. Without that a
Plasma login fails, and every login after it, because lightdm reads its settings only when it starts.

## What it does besides installing
- **Keyboard**: the layouts and the keys to switch them as X has them. Qubes takes the present layout from Xorg, which XWayland doesn't offer
  (QubesOS/qubes-core-admin-client pull request 556), so `layout-follow` hands it to the qubes.
- **Screens**: the same size and rate as in Xfce, and scale 1, once, at the first login.
- **Lock and screen off**: after as many minutes as in Xfce. No sleep when idle.
- **Display access** for dom0's services, and display `:0`, which some of them expect.
- Settings for Qt programs in Xfce (`~/.xprofile`) don't come along, and the CDE panel for Xfce starts in Xfce only.
- KDE's index of files and its wallet are off. KDE also keeps settings for GTK programs in `~/.config/gtk-3.0` and `gtk-4.0`; Xfce's own settings go
  before them, and `back` takes them out.
- It refuses when dnf would remove a package or update one that could need a restart of dom0 (Xen, kernel, Qubes' core).

To have Plasma offered first: `touch ~/.config/plasma-beside-first`.

## The CDE look
`../desktop/cde-desktop install`, in Plasma. Where the CDE panel for Xfce is installed, both share its settings, favourites and palette. The panel's program is
replaced by the kit's, which serves both, and the one from before comes back with `cde-desktop remove` (which `plasma-beside back` calls).

## Test
`test/` makes a virtual machine with Fedora 41 and Qubes' own packages for dom0's desktop, and goes the whole way through the login screen by a keyboard: Xfce with the CDE
panel, `look`, `install`, Plasma, lock and unlock, CDE in Plasma, Xfce again, `back`, and compares packages, /etc and the home folder. There are no qubes in it and no real graphics
card, and `qubesd` and the download are stand-ins.
`pack.sh` makes one file of it all for dom0.
