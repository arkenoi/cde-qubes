/* cde-decor: GTK 3 module for the CDE theme.
 * In xfce4-terminal only: adds the style class "cde-decorated" to its windows
 * while they have window-manager borders, so the theme draws the terminal's
 * frame only then (View > Window Borders). GTK modules are listed for all GTK 3
 * programs; in every other program this module returns at once and does nothing.
 * Built without GTK headers on purpose (prototypes below are the stable GTK 3 ABI):
 *   cc -O2 -shared -fPIC -Wl,--no-as-needed -Wl,-z,defs -o libcde-decor.so cde-decor.c \
 *      -l:libgtk-3.so.0 -l:libgobject-2.0.so.0 -l:libglib-2.0.so.0
 * Linking GTK explicitly matters: apps that load GTK privately (python gi, plugin
 * hosts) would otherwise crash with "undefined symbol" when the module calls GTK.
 * SPDX-License-Identifier: MIT */
typedef int gboolean; typedef unsigned int guint; typedef unsigned long gulong;
typedef unsigned long GType; typedef void *gpointer;
typedef gboolean (*GSignalEmissionHook)(void *ihint, guint n, const void *params, gpointer data);
extern GType gtk_widget_get_type(void), gtk_window_get_type(void);
extern guint g_signal_lookup(const char *name, GType t);
extern gulong g_signal_add_emission_hook(guint id, unsigned int detail, GSignalEmissionHook h, gpointer d, void *destroy);
extern gulong g_signal_connect_data(gpointer inst, const char *sig, void *cb, gpointer d, void *destroy, int flags);
extern gpointer g_value_get_object(const void *value);
extern gpointer g_type_class_ref(GType t);
extern gboolean g_type_check_instance_is_a(gpointer inst, GType t);
extern gpointer g_object_get_data(gpointer o, const char *k);
extern void g_object_set_data(gpointer o, const char *k, gpointer v);
extern gboolean gtk_window_get_decorated(gpointer w);
extern gpointer gtk_widget_get_style_context(gpointer w);
extern void gtk_style_context_add_class(gpointer c, const char *n);
extern void gtk_style_context_remove_class(gpointer c, const char *n);
extern const char *g_get_prgname(void);
extern int strcmp(const char *a, const char *b);

static void update(gpointer win)
{
    gpointer ctx = gtk_widget_get_style_context(win);
    if (gtk_window_get_decorated(win)) gtk_style_context_add_class(ctx, "cde-decorated");
    else gtk_style_context_remove_class(ctx, "cde-decorated");
}

static void on_notify(gpointer win, gpointer pspec, gpointer data) { (void)pspec; (void)data; update(win); }

static gboolean on_realize(void *ihint, guint n, const void *params, gpointer data)
{
    (void)ihint; (void)data;
    if (n < 1) return 1;
    gpointer w = g_value_get_object(params);   /* params[0] = the instance */
    if (w && g_type_check_instance_is_a(w, gtk_window_get_type()) && !g_object_get_data(w, "cde-decor")) {
        g_object_set_data(w, "cde-decor", (gpointer)1);
        g_signal_connect_data(w, "notify::decorated", (void *)on_notify, 0, 0, 0);
        update(w);
    }
    return 1;  /* keep the hook */
}

void gtk_module_init(int *argc, char ***argv)
{
    (void)argc; (void)argv;
    /* GTK has set the program name (from argv[0]) before it loads modules */
    const char *prg = g_get_prgname();
    if (!prg || strcmp(prg, "xfce4-terminal") != 0)
        return;
    /* the module may load before any widget exists: make sure the class (and so
       its "realize" signal) is set up, then hook it */
    g_type_class_ref(gtk_widget_get_type());
    guint id = g_signal_lookup("realize", gtk_widget_get_type());
    if (id)
        g_signal_add_emission_hook(id, 0, on_realize, 0, 0);
}
