CDE look for Qubes 4.3 templates (Fedora, Debian, Whonix Workstation and Gateway)
==============================================================================

Installs, inside each template you name:
  /usr/share/themes/cdetheme          CDE/Motif GTK 2/3/4 theme (Broica palette, Charis SIL 13px)
  /usr/share/icons/NsCDE              NsCDE icon theme
  /usr/share/fonts/cde-charis-sil     Charis SIL font (SIL Open Font License, OFL.txt)
  /usr/share/cde-qubes/               Firefox, Chromium, Obsidian looks; Qt palette;
                                      xdg/kdeglobals (the same look for Qt's built-in KDE theme)
  /etc/profile.d/cde-qt.sh            Qt apps follow the theme (QT_STYLE_OVERRIDE=Windows):
                                      Qt 6's GTK plugin with QT_GUI_GTK_JSON where the template
                                      has it, else Qt's built-in KDE theme reading our
                                      kdeglobals (QT_QPA_PLATFORMTHEME=kde, KDE_SESSION_VERSION)
  /etc/zprofile.d/90_cde-qt.zsh       links to it, where those directories exist. Whonix /
  /etc/X11/Xsession.d/90_cde-qt       Kicksecure: users log in with zsh, which reads only
                                      /etc/zprofile.d, and Whonix sets its own Qt theme again
                                      when the GUI session starts (Xsession.d), which menu
                                      apps inherit; ours run after it
  /usr/lib/systemd/user-environment-generators/90-cde-qt
                                      the same for apps run as systemd user services
                                      (sdwdate-gui's tray), which never read profile.d
  Whonix tools' icon files            CDE icons for Whonix's own tools (see Notes), swapped
                                      in with dpkg-divert; originals kept as *.cde-orig
  /usr/bin/cde-theme-apply            per-qube helper
  /usr/lib/cde-qubes/                 cde-decor GTK module (src/cde-decor.c): lets the
                                      terminal frame follow "Window Borders"
and makes cdetheme + NsCDE the default in /etc/gtk-3.0/settings.ini,
/etc/gtk-4.0/settings.ini, /etc/gtk-2.0/gtkrc and the Xfce xsettings default
(/etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xsettings.xml). The originals are
saved in /var/lib/cde-qubes/backup and restored by --uninstall.

Install (dom0, as your normal user):
  tar -xzf cde-qubes43-template.tar.gz
  cd cde-qubes43-template
  ./install-template.sh fedora-42-xfce debian-13-xfce whonix-workstation-18 whonix-gateway-18

The script starts each template, pipes the files in (dom0 -> template only),
runs payload/setup.sh as root there, refreshes the Qubes menu entries and icons
from it (qvm-sync-appmenus, which also updates the qubes based on it), and shuts
the template down again if it wasn't running. Then restart the qubes based on
those templates.

In a qube that still shows its old look (it has its own theme setting in its
home directory), run once:   cde-theme-apply
Browsers, per qube:          cde-theme-apply --firefox     (close Firefox first)
                             cde-theme-apply --chromium    (prints the 2 steps to load it)
Obsidian, per qube:          cde-theme-apply --obsidian    (all vaults it knows; or name vault dirs)
Undo per qube:               cde-theme-apply --revert / --revert-firefox / --revert-obsidian

Remove from a template:      ./install-template.sh --uninstall <template>

Notes
- Whonix 18 (Workstation and Gateway) is LXQt, with Qt 6 apps (QTerminal,
  PCManFM-Qt, FeatherPad, VLC, ...) and Qt 5 ones (Whonix's own tools). It has
  no GTK plugin for Qt and no theme plugin for Qt 5, so both use Qt's built-in
  KDE theme with our kdeglobals: CDE colours (slate text fields and lists, as in
  the GTK theme), bevelled style, Charis SIL, NsCDE icons; where NsCDE has no
  icon, Papirus (Whonix's own theme) fills in. Nothing from KDE is needed.
  Apps started from the Qubes menu get the GUI session's environment (or, before
  the session is up, the user's login shell's: zsh on Whonix). Whonix sets
  QT_QPA_PLATFORMTHEME=lxqt in both places, so the Qt settings are applied after
  it in both: /etc/X11/Xsession.d/90_cde-qt and /etc/zprofile.d/90_cde-qt.zsh. QTerminal's text area keeps its own colour
  scheme, as xfce4-terminal's does on Fedora / Debian; its menus, tabs and
  scrollbar follow the theme.
  Qt apps there use Qt's own file dialogs instead of LXQt's, dialog buttons
  in KDE's order, and toolbars that follow the theme show text beside their
  icons (Qt's KDE theme has no icons-only setting); items still open on a
  double click.
- Whonix's own tools name their icons by file, so they get CDE icons by file:
  Tor Browser and Tor Browser Downloader (menu icons only), System Check, Setup
  Wizard, Repository, sdwdate (menu, tray status icons, tray menu), Anon
  Connection Wizard, Tor Control Panel, Restart Tor GUI, Nyx, Reload / Stop Tor,
  Tor User Config / Examples, the firewall entries, Documentation, Forum, Blog,
  Telegram News, Donate, Contribute. Package upgrades keep the CDE icons;
  --uninstall puts the originals back. Generated by src/whonix_icons.py.
- Not restyled on Whonix: Tor Browser itself (restyling it changes how pages
  render and makes you stand out; the helper doesn't touch it either), "Tor
  Data" (it uses Oxygen's folder icon), and in the Qubes menu the icons of
  regular apps (KeePassXC, Electrum, VLC, ...), which, as on Fedora and Debian,
  stay their own there.
- If a qube still shows its old look (its user has own GTK settings or own
  colours in ~/.config/kdeglobals), run cde-theme-apply in the qube.
- xfce4-terminal: the CDE frame around the terminal is drawn only while the
  window has borders (View > Window Borders). This needs the cde-decor module,
  which is added to GTK's module list (gtk-modules / xsettings Gtk/Modules);
  it acts only in xfce4-terminal and does nothing in other programs.
- Qt apps on Fedora / Debian: with Qt 6's GTK plugin (Fedora; Debian's
  qt6-gtk-platformtheme) Qt 6 apps get the exact CDE colours (Qt 6.5 or newer)
  and Qt 5 apps colours Qt derives from the GTK theme. Without it (plain Debian)
  both use the built-in KDE theme as on Whonix, with exact colours.
- KeePassXC draws its own light theme unless its Settings > Interface >
  Application theme is "Classic"; then it follows the CDE look.
- Nothing is downloaded inside the template; everything comes from this tarball.
