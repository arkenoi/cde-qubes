# plasma-beside: settings for Qt programs in Xfce (~/.xprofile) must not come along into Plasma, which would look wrong with them.
# A variable can only be emptied here, which Qt takes as not set.
case "${QT_QPA_PLATFORMTHEME:-}" in gtk*|qt5ct|qt6ct|xdgdesktopportal) export QT_QPA_PLATFORMTHEME= ;; esac
[ -z "${QT_STYLE_OVERRIDE:-}" ] || export QT_STYLE_OVERRIDE=
[ -z "${QT_GUI_GTK_JSON:-}" ] || export QT_GUI_GTK_JSON=
