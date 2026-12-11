/* cde-decor for templates: src/cde-decor/cde-decor.c (the xfce4-terminal frame,
 * unchanged, shared with dom0) plus the CDE look for Orage, the Xfce calendar.
 * build.sh compiles this file instead of cde-decor.c for the template tarball, so
 * the module keeps its one path (/usr/lib/cde-qubes/libcde-decor.so), which
 * setup.sh and cde-theme-apply already put in GTK's module list:
 *   cc -O2 -shared -fPIC -Wl,--no-as-needed -Wl,-z,defs -I src/cde-decor \
 *      -o libcde-decor.so template/src/cde-decor-orage.c \
 *      -l:libgtk-3.so.0 -l:libgdk-3.so.0 -l:libgobject-2.0.so.0 -l:libglib-2.0.so.0
 *
 * Why a module: Orage loads its own colours (Default/orage-4.0/gtk.css, owned by
 * the orage package: gold "today", red Sunday, white/grey hour rows, red and blue
 * to-dos) at GTK_STYLE_PROVIDER_PRIORITY_APPLICATION (600), which beats any GTK
 * theme (200). Replacing that file would be undone by package updates (no
 * dpkg-divert on Fedora), and a copy earlier in XDG_DATA_DIRS needs environment
 * hooks and applies under every GTK theme. So in Orage only, and only while the
 * GTK theme is cdetheme, this adds /usr/share/cde-qubes/orage.css above Orage's
 * CSS (700) and below the user's own ~/.config/gtk-3.0/gtk.css (800).
 * Orage's event list also sets pure "Blue" / "Red" text on its cells directly
 * (event-list.c, cell renderer properties, out of CSS's reach): those two colours
 * are swapped for cdetheme's palette colours as they are set, and text on a light
 * category colour (Flags column) is made the theme's dark text.
 * Claws Mail gets the Solaris CDE Mailer toolbar layout the same way
 * (/usr/share/cde-qubes/claws.css at 700: its drop-down arrow halves hidden, 30x30
 * buttons 12 px apart), only while the GTK theme is cdetheme and only for a user who
 * ran "cde-theme-apply --claws" (it leaves the marker $XDG_DATA_HOME/cde-qubes/
 * claws-toolbar; --revert-claws removes it). GTK CSS cannot be scoped to one program, so in any other program these
 * rules would hide every GtkMenuToolButton's menu.
 * In dom0 and in every other program nothing of this runs.
 * SPDX-License-Identifier: MIT */
#define gtk_module_init cde_decor_module_init   /* the terminal part's entry point */
#include "cde-decor.c"
#undef gtk_module_init

extern gpointer gtk_css_provider_new(void);
extern gboolean gtk_css_provider_load_from_path(gpointer p, const char *path, void **err);
extern void gtk_style_context_add_provider_for_screen(gpointer screen, gpointer provider, guint prio);
extern gpointer gtk_widget_get_screen(gpointer w);
extern gpointer gdk_screen_get_default(void);
extern gpointer gtk_settings_get_default(void);
extern void g_object_get(gpointer o, const char *first, ...);
extern void g_object_set(gpointer o, const char *first, ...);
extern void g_object_unref(gpointer o);
extern void g_free(gpointer p);
extern int access(const char *path, int mode);
extern void gtk_style_context_remove_provider_for_screen(gpointer screen, gpointer provider);
extern const char *g_get_home_dir(void);
extern char *g_build_filename(const char *first, ...);
typedef struct { double red, green, blue, alpha; } GdkRGBA;
typedef struct _GList { gpointer data; struct _GList *next, *prev; } GList;
extern GType gtk_tree_view_get_type(void), gtk_cell_renderer_text_get_type(void);
extern GList *gtk_tree_view_get_columns(gpointer tv);
extern GList *gtk_cell_layout_get_cells(gpointer layout);
extern void g_list_free(GList *l);
extern gpointer gtk_style_context_new(void);
extern gboolean gtk_style_context_lookup_color(gpointer c, const char *name, GdkRGBA *out);
extern void gdk_rgba_free(GdkRGBA *c);
extern const char *g_get_user_data_dir(void);

#ifndef ORAGE_CSS   /* overridable only for tests (-DORAGE_CSS=...) */
#define ORAGE_CSS "/usr/share/cde-qubes/orage.css"
#endif
static int css_done, ours;
static gpointer css_screen, css_provider;
static int state[3];   /* theme_color cache: 0 not looked up, 1 found, 2 missing */

/* Ours only while the GTK theme is cdetheme (orage.css uses its colour names: under
   another theme they don't exist and the to-dos would turn invisible) and while the
   user has no Orage colours of their own (~/.themes/orage-4.0/gtk.css, which Orage
   itself loads instead of its packaged file: theirs wins, we stay out). */
static int want_ours(void)
{
    char *theme = 0;
    g_object_get(gtk_settings_get_default(), "gtk-theme-name", &theme, (void *)0);
    int ok = theme && strcmp(theme, "cdetheme") == 0;
    g_free(theme);
    if (ok) {
        char *own = g_build_filename(g_get_home_dir(), ".themes", "orage-4.0", "gtk.css", (void *)0);
        if (own && access(own, 0 /* F_OK */) == 0) ok = 0;
        g_free(own);
    }
    return ok && access(ORAGE_CSS, 4 /* R_OK */) == 0;
}

/* add or take away orage.css to match want_ours(); the palette colours are looked
   up again (another palette, another theme) */
static void orage_apply(void)
{
    int want = want_ours();
    state[0] = state[1] = state[2] = 0;
    if (want && !ours) {
        if (!css_provider) {
            css_provider = gtk_css_provider_new();
            gtk_css_provider_load_from_path(css_provider, ORAGE_CSS, 0);
        }
        gtk_style_context_add_provider_for_screen(css_screen, css_provider, 700);
    } else if (!want && ours && css_provider) {
        gtk_style_context_remove_provider_for_screen(css_screen, css_provider);
    }
    ours = want;
}

static void theme_changed(gpointer settings, gpointer pspec, gpointer data)
{
    (void)settings; (void)pspec; (void)data;
    if (css_screen) orage_apply();
}

/* once, as early as a screen exists: Orage's tray date icon (when built with it)
   is drawn before any widget is realized; afterwards it follows the theme */
static void orage_add_css(gpointer screen)
{
    if (css_done || !screen) return;
    css_done = 1;
    css_screen = screen;
    g_signal_connect_data(gtk_settings_get_default(), "notify::gtk-theme-name",
                          (void *)theme_changed, 0, 0, 0);
    orage_apply();
}

/* the theme's palette colour NAME, looked up once per theme (this runs for every cell) */
static int theme_color(const char *name, GdkRGBA *out)
{
    static const char *names[] = { "ts_color_1", "ts_color_6", "fg_gen" };
    static GdkRGBA cols[3];
    for (int i = 0; i < 3; i++)
        if (strcmp(name, names[i]) == 0) {
            if (!state[i]) {
                gpointer ctx = gtk_style_context_new();   /* screen-wide: theme colours */
                state[i] = gtk_style_context_lookup_color(ctx, name, &cols[i]) ? 1 : 2;
                g_object_unref(ctx);
            }
            *out = cols[i];
            return state[i] == 1;
        }
    return 0;
}

/* a cell renderer property changed (Orage sets them per row in its data funcs) */
static void fg_notify(gpointer r, gpointer pspec, gpointer data)
{
    static int busy;   /* our own g_object_set below notifies again */
    (void)pspec; (void)data;
    if (busy || !ours) return;
    GdkRGBA *c = 0, *bg = 0, n;
    gboolean fg_set = 0, bg_set = 0;
    g_object_get(r, "foreground-rgba", &c, "foreground-set", &fg_set,
                 "background-rgba", &bg, "background-set", &bg_set, (void *)0);
    const char *name = 0;
    /* Orage's "Blue" (event happening now, to-do due now) and "Red" (overdue
       to-do) are 1.7:1 and 1.3:1 on cdetheme's slate lists: a cool and a warm light
       palette colour instead, readable on slate and unlike each other */
    if (c && c->red == 0 && c->green == 0 && c->blue == 1) name = "ts_color_6";
    else if (c && c->red == 1 && c->green == 0 && c->blue == 0) name = "ts_color_1";
    busy = 1;
    if (name && theme_color(name, &n)) {
        g_object_set(r, "foreground-rgba", &n, (void *)0);
    } else {
        /* the Flags column is filled with the user's category colour, under the
           list's white text: on a light colour, write it in the theme's dark text */
        int ours = g_object_get_data(r, "cde-cat") != 0;
        int light = bg_set && bg && 0.2126 * bg->red + 0.7152 * bg->green + 0.0722 * bg->blue > 0.5;
        if (light && (ours || !fg_set) && theme_color("fg_gen", &n)) {
            if (!ours || !fg_set)
                g_object_set(r, "foreground-rgba", &n, (void *)0);
            g_object_set_data(r, "cde-cat", (gpointer)1);
        } else if (!light && ours) {
            g_object_set(r, "foreground-set", 0, (void *)0);
            g_object_set_data(r, "cde-cat", 0);
        }
    }
    busy = 0;
    if (c) gdk_rgba_free(c);
    if (bg) gdk_rgba_free(bg);
}

static void hook_treeview(gpointer tv)
{
    GList *cols = gtk_tree_view_get_columns(tv);
    for (GList *l = cols; l; l = l->next) {
        GList *cells = gtk_cell_layout_get_cells(l->data);
        for (GList *k = cells; k; k = k->next)
            if (g_type_check_instance_is_a(k->data, gtk_cell_renderer_text_get_type())
                && !g_object_get_data(k->data, "cde-fg")) {
                g_object_set_data(k->data, "cde-fg", (gpointer)1);
                /* plain "notify": Orage sets "foreground" by name, which notifies
                   "foreground" but not "foreground-rgba" */
                g_signal_connect_data(k->data, "notify", (void *)fg_notify, 0, 0, 0);
            }
        g_list_free(cells);
    }
    g_list_free(cols);
}

static gboolean orage_realize(void *ihint, guint n, const void *params, gpointer data)
{
    (void)ihint; (void)data;
    if (n < 1) return 1;
    gpointer w = g_value_get_object(params);   /* params[0] = the instance */
    if (!w) return 1;
    if (!css_done) orage_add_css(gtk_widget_get_screen(w));   /* no screen at init */
    /* tree views are hooked under any theme (the theme can change later);
       fg_notify does nothing while orage.css is not ours */
    if (g_type_check_instance_is_a(w, gtk_tree_view_get_type()) && !g_object_get_data(w, "cde-tv")) {
        g_object_set_data(w, "cde-tv", (gpointer)1);
        hook_treeview(w);
        /* the event list re-creates its Time column after it is shown */
        g_signal_connect_data(w, "columns-changed", (void *)hook_treeview, 0, 0, 0);
    }
    return 1;  /* keep the hook: tree views are hooked as they are realized */
}

/* ---- Claws Mail ---- */
#ifndef CLAWS_CSS   /* overridable only for tests (-DCLAWS_CSS=...) */
#define CLAWS_CSS "/usr/share/cde-qubes/claws.css"
#endif
static gpointer claws_provider;
static int claws_ours;

static int claws_want(void)
{
    char *theme = 0;
    g_object_get(gtk_settings_get_default(), "gtk-theme-name", &theme, (void *)0);
    int ok = theme && strcmp(theme, "cdetheme") == 0;
    g_free(theme);
    if (ok) {   /* $XDG_DATA_HOME/cde-qubes/claws-toolbar, as cde-theme-apply --claws leaves it */
        char *mark = g_build_filename(g_get_user_data_dir(), "cde-qubes", "claws-toolbar", (void *)0);
        ok = mark && access(mark, 0 /* F_OK */) == 0;
        g_free(mark);
    }
    return ok && access(CLAWS_CSS, 4 /* R_OK */) == 0;
}

/* add or take away claws.css to match claws_want(); 0 while there is no screen yet */
static int claws_apply(void)
{
    gpointer screen = gdk_screen_get_default();
    if (!screen) return 0;
    int want = claws_want();
    if (want && !claws_ours) {
        if (!claws_provider) {
            claws_provider = gtk_css_provider_new();
            gtk_css_provider_load_from_path(claws_provider, CLAWS_CSS, 0);
        }
        gtk_style_context_add_provider_for_screen(screen, claws_provider, 700);
    } else if (!want && claws_ours && claws_provider) {
        gtk_style_context_remove_provider_for_screen(screen, claws_provider);
    }
    claws_ours = want;
    return 1;
}

static void claws_theme_changed(gpointer settings, gpointer pspec, gpointer data)
{
    (void)settings; (void)pspec; (void)data;
    claws_apply();
}

static int claws_started;
static void claws_start(void)
{
    if (claws_started || !claws_apply()) return;
    claws_started = 1;
    g_signal_connect_data(gtk_settings_get_default(), "notify::gtk-theme-name",
                          (void *)claws_theme_changed, 0, 0, 0);
}

static gboolean claws_realize(void *ihint, guint n, const void *params, gpointer data)
{
    (void)ihint; (void)n; (void)params; (void)data;
    claws_start();
    return !claws_started;   /* drop the hook once the CSS is in place */
}

void gtk_module_init(int *argc, char ***argv)
{
    const char *prg = g_get_prgname();
    if (prg && strcmp(prg, "claws-mail") == 0) {
        claws_start();
        if (!claws_started) {   /* no screen yet: the first realized widget adds it */
            g_type_class_ref(gtk_widget_get_type());
            guint id = g_signal_lookup("realize", gtk_widget_get_type());
            if (id)
                g_signal_add_emission_hook(id, 0, claws_realize, 0, 0);
        }
        return;
    }
    if (!prg || strcmp(prg, "orage") != 0) {
        cde_decor_module_init(argc, argv);   /* xfce4-terminal, or nothing */
        return;
    }
    g_type_class_ref(gtk_widget_get_type());
    guint id = g_signal_lookup("realize", gtk_widget_get_type());
    if (id)
        g_signal_add_emission_hook(id, 0, orage_realize, 0, 0);
    /* modules named in settings load once the display is open, so the screen
       normally exists here; else the realize hook adds the CSS */
    orage_add_css(gdk_screen_get_default());
}
