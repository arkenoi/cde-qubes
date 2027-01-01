/* CDE window frame for KWin 6, in the colour dom0 gives each qube.
 *
 * The lines are those of Motif's own window manager, mwm 2.3.8, to the pixel (test/compare.py), with the
 * border CDE has (6 pixels: 2 light, 3 colour, 1 joint). The two shades of each colour are computed as
 * Motif does it (lib/Xm/Color.c, CalculateColorsRGB). No code is taken from Motif.
 *
 * Not as in Motif: the text is black or white by contrast (Motif writes white on yellow), a window without
 * the focus has a paler tone of its own colour, and a close button is drawn if KWin's settings ask for one.
 *
 * Colour: only from KWin's palette of the window. KWin reads it from the file that Qubes' GUI daemon
 * names (_KDE_NET_WM_COLOR_SCHEME, set by dom0 from the qube's label). Nothing here looks at the
 * window's contents, class or title to choose a colour.
 * The frame is always there: KWin's setting "no borders" is ignored on purpose.
 *
 * SPDX-License-Identifier: MIT */
#include <KDecoration3/DecoratedWindow>
#include <KDecoration3/Decoration>
#include <KDecoration3/DecorationButton>
#include <KDecoration3/DecorationButtonGroup>
#include <KDecoration3/DecorationSettings>
#include <KPluginFactory>
#include <QFontMetricsF>
#include <QPainter>
#include <cmath>

using namespace KDecoration3;
using Type = DecorationButtonType;

constexpr int B = 6;              // the whole border
constexpr int MIN_TITLE = 17;     // mwm's, with the font "fixed"

static QColor mix(const QColor &a, const QColor &b, qreal t)
{
    return QColor::fromRgbF(a.redF() + (b.redF() - a.redF()) * t, a.greenF() + (b.greenF() - a.greenF()) * t,
                            a.blueF() + (b.blueF() - a.blueF()) * t);
}

static qreal luminance(const QColor &c)
{
    auto f = [](qreal v) { return v <= 0.04045 ? v / 12.92 : std::pow((v + 0.055) / 1.055, 2.4); };
    return 0.2126 * f(c.redF()) + 0.7152 * f(c.greenF()) + 0.0722 * f(c.blueF());
}

struct Shades { QColor base, light, dark, text; };

// Motif's two shades of a colour: the light one for top and left, the dark one for bottom and right
static void motifShadows(const QColor &c, QColor &light, QColor &dark)
{
    const qreal brightness = 0.75 * (c.redF() + c.greenF() + c.blueF()) / 3
        + 0.25 * (0.30 * c.redF() + 0.59 * c.greenF() + 0.11 * c.blueF());
    if (brightness < 0.20) {            // on very dark colours both are lighter
        light = mix(c, Qt::white, 0.50);
        dark = mix(c, Qt::white, 0.30);
    } else if (brightness > 0.93) {     // on very light ones both are darker
        light = mix(c, Qt::black, 0.20);
        dark = mix(c, Qt::black, 0.40);
    } else {
        light = mix(c, Qt::white, 0.50 + 0.10 * brightness);
        dark = mix(c, Qt::black, 0.60 - 0.20 * brightness);
    }
}

class Frame : public Decoration
{
    Q_OBJECT
public:
    explicit Frame(QObject *parent = nullptr, const QVariantList &args = {}) : Decoration(parent, args) {}
    bool init() override;
    void paint(QPainter *p, const QRectF &area) override;
    Shades shades() const;
    int titleHeight() const;          // the bar without the border above it
private:
    void layout();
    void arrange();
    void frame(QPainter *p, const Shades &s) const;
    void title(QPainter *p, const Shades &s) const;
    bool full() const { return !window()->isMaximized(); }
    DecorationButtonGroup *m_left = nullptr, *m_right = nullptr;
};

class Button : public DecorationButton
{
    Q_OBJECT
public:
    Button(Type type, Frame *frame, QObject *parent) : DecorationButton(type, frame, parent), m_frame(frame)
    {
        const int h = frame->titleHeight();
        setGeometry(QRectF(0, 0, h, h));
    }
    static DecorationButton *create(Type type, Decoration *deco, QObject *parent)
    {
        auto *frame = qobject_cast<Frame *>(deco);
        auto *b = new Button(type, frame, parent);
        auto *w = frame->window();
        // a button that the window can't use is left out, as in Xfce
        switch (type) {
        case Type::Close: b->setVisible(w->isCloseable()); break;
        case Type::Maximize: b->setVisible(w->isMaximizeable()); break;
        case Type::Minimize: b->setVisible(w->isMinimizeable()); break;
        case Type::Shade: b->setVisible(w->isShadeable()); break;
        case Type::ContextHelp: b->setVisible(w->providesContextHelp()); break;
        case Type::ApplicationMenu: b->setVisible(w->hasApplicationMenu()); break;
        default: break;
        }
        return b;
    }
    void paint(QPainter *p, const QRectF &area) override;
private:
    Frame *m_frame;
};

// ---- lines, in whole pixels

static void fill(QPainter *p, int x, int y, int w, int h, const QColor &c)
{
    if (w > 0 && h > 0) p->fillRect(QRect(x, y, w, h), c);
}

static void box(QPainter *p, int x, int y, int w, int h, const QColor &topLeft, const QColor &bottomRight)
{
    fill(p, x, y, w, 1, topLeft);
    fill(p, x, y, 1, h, topLeft);
    fill(p, x + 1, y + h - 1, w - 1, 1, bottomRight);
    fill(p, x + w - 1, y + 1, 1, h - 1, bottomRight);
}

// ---- frame

int Frame::titleHeight() const
{
    return qMax(MIN_TITLE, qRound(QFontMetricsF(settings()->font()).height()) + 2);
}

Shades Frame::shades() const
{
    Shades s;
    s.base = window()->color(ColorGroup::Active, ColorRole::TitleBar);
    s.base.setAlpha(255);
    // without the focus a paler tone of the same colour; dark ones change less, or black would become gray's
    if (!window()->isActive()) s.base = mix(s.base, Qt::white, 0.18 + 0.20 * luminance(s.base));
    motifShadows(s.base, s.light, s.dark);
    // black or white, whichever reads better on the colour
    const qreal l = luminance(s.base);
    s.text = 1.05 / (l + 0.05) >= (l + 0.05) / 0.05 ? Qt::white : Qt::black;
    return s;
}

bool Frame::init()
{
    auto *w = window();
    auto redraw = [this] { update(); };
    setOpaque(true);
    m_left = new DecorationButtonGroup(DecorationButtonGroup::Position::Left, this, &Button::create);
    m_right = new DecorationButtonGroup(DecorationButtonGroup::Position::Right, this, &Button::create);
    layout();
    connect(w, &DecoratedWindow::activeChanged, this, redraw);
    connect(w, &DecoratedWindow::paletteChanged, this, redraw);
    connect(w, &DecoratedWindow::captionChanged, this, [this] { arrange(); update(); });
    connect(w, &DecoratedWindow::sizeChanged, this, [this] { layout(); update(); });
    connect(w, &DecoratedWindow::maximizedChanged, this, [this] { layout(); update(); });
    connect(settings().get(), &DecorationSettings::reconfigured, this, [this] { layout(); update(); });
    return true;
}

void Frame::layout()
{
    const int t = titleHeight(), b = full() ? B : 0;
    setBorders(QMarginsF(b, b + t, b, b));
    setTitleBar(QRectF(b, b, window()->width(), t));      // without the border: its upper edge and corners resize
    arrange();
}

// The qube's name comes first: buttons give way when a window is too narrow for both.
void Frame::arrange()
{
    const int b = full() ? B : 0, h = titleHeight();
    const QString caption = window()->caption();
    const int end = caption.startsWith(QLatin1Char('[')) ? caption.indexOf(QLatin1Char(']')) + 1 : 0;
    const qreal name = end > 0 ? QFontMetricsF(settings()->font()).horizontalAdvance(caption.left(end) + QStringLiteral(" …")) + 10 : 40;
    // not size(): while KWin swaps frames it doesn't include the new borders yet
    const qreal room = window()->width() - name;
    QList<DecorationButton *> buttons;
    for (auto *group : {m_right, m_left})
        for (auto *button : group->buttons()) buttons << button;
    qreal used = 0;
    auto importance = [](const DecorationButton *x) {
        return x->type() == Type::Close ? 0 : x->type() == Type::Menu ? 1 : x->type() == Type::Maximize ? 2 : x->type() == Type::Minimize ? 3 : 4;
    };
    std::stable_sort(buttons.begin(), buttons.end(), [&](auto *x, auto *y) { return importance(x) < importance(y); });
    for (auto *button : buttons) {
        if (!button->isVisible() && !button->property("gaveWay").toBool()) continue;
        const bool fits = used + h <= room;
        button->setVisible(fits);
        button->setProperty("gaveWay", !fits);
        if (fits) used += h;
    }
    m_left->setPos(QPointF(b, b));
    m_right->setPos(QPointF(b + window()->width() - m_right->geometry().width(), b));
}

void Frame::paint(QPainter *p, const QRectF &area)
{
    const Shades s = shades();
    p->save();
    p->setRenderHint(QPainter::Antialiasing, false);
    p->setClipRect(area, Qt::IntersectClip);
    p->fillRect(rect(), s.base);
    if (full()) frame(p, s);
    title(p, s);
    p->restore();
    m_left->paint(p, area);
    m_right->paint(p, area);
}

void Frame::frame(QPainter *p, const Shades &s) const
{
    const int W = qRound(size().width()), H = qRound(size().height()), T = B + titleHeight();
    // outer bevel, two pixels wide, mitred at the corners
    fill(p, 0, 0, W, 1, s.light);
    fill(p, 0, 1, W - 1, 1, s.light);
    fill(p, 0, 0, 1, H, s.light);
    fill(p, 1, 0, 1, H - 1, s.light);
    fill(p, W - 1, 1, 1, H - 1, s.dark);
    fill(p, W - 2, 2, 1, H - 2, s.dark);
    fill(p, 1, H - 1, W - 1, 1, s.dark);
    fill(p, 2, H - 2, W - 2, 1, s.dark);
    // the joint around title and contents
    fill(p, B - 1, B - 1, W - 2 * B + 2, 1, s.dark);
    fill(p, B - 1, B - 1, 1, H - 2 * B + 1, s.dark);
    fill(p, W - B, B, 1, H - 2 * B + 1, s.light);
    fill(p, B - 1, H - B, W - 2 * B + 2, 1, s.light);
    fill(p, B - 1, H - B, 1, 1, s.dark);
    // the grooves between the eight pieces of the border, in line with the outer buttons
    const int across = B + titleHeight();
    if (W >= 2 * across) {
        for (const int x : {across - 1, W - across - 1}) {
            fill(p, x, 1, 1, B - 1, s.dark);
            fill(p, x + 1, 1, 1, B - 1, s.light);
            fill(p, x, H - B + 1, 1, B - 1, s.dark);
            fill(p, x + 1, H - B + 1, 1, B - 2, s.light);
        }
    }
    if (H >= 2 * T) {
        for (const int y : {T - 1, H - T - 1}) {
            fill(p, 1, y, B - 1, 1, s.dark);
            fill(p, 0, y + 1, B, 1, s.light);
            fill(p, W - B + 1, y, B - 1, 1, s.dark);
            fill(p, W - B, y + 1, B - 1, 1, s.light);
        }
    }
}

void Frame::title(QPainter *p, const Shades &s) const
{
    const int W = qRound(size().width()), b = full() ? B : 0, h = titleHeight();
    const int x0 = b + qRound(m_left->geometry().width()), x1 = W - b - qRound(m_right->geometry().width());
    box(p, x0, b, x1 - x0, h, s.light, s.dark);
    const QFont font = settings()->font();
    const QRectF room(x0 + 4, b + 1, x1 - x0 - 8, h - 2);
    // cut at the end, never in the middle: the qube's name stands at the beginning
    const QString text = QFontMetricsF(font).elidedText(window()->caption(), Qt::ElideRight, room.width());
    p->setFont(font);
    p->setPen(s.text);
    p->drawText(room, Qt::AlignCenter | Qt::TextSingleLine | Qt::TextForceLeftToRight, text);
}

void Button::paint(QPainter *p, const QRectF &area)
{
    if (!isVisible() || !geometry().intersects(area) || type() == Type::Spacer) return;
    const Shades s = m_frame->shades();
    const int h = qRound(geometry().height()), w = qRound(geometry().width());
    const bool down = isPressed() || (isChecked() && type() != Type::Maximize);
    const QColor &lit = s.light, &dim = s.dark;
    p->save();
    p->setRenderHint(QPainter::Antialiasing, false);
    p->translate(geometry().topLeft());
    fill(p, 0, 0, w, h, s.base);
    box(p, 0, 0, w, h, down ? dim : lit, down ? lit : dim);
    const int cx = w / 2, cy = h / 2;
    auto line = [&](std::initializer_list<QPoint> points, const QColor &c) {
        for (const QPoint &q : points) fill(p, cx + q.x(), cy + q.y(), 1, 1, c);
    };
    switch (type()) {
    case Type::Menu: {
        box(p, 4, (h - 4) / 2, w - 8, 4, lit, dim);
        break;
    }
    case Type::ApplicationMenu:
        for (const int y : {-4, 0, 4}) box(p, cx - 5, cy + y - 1, 10, 2, lit, dim);
        break;
    case Type::Minimize:
        box(p, (h - 4) / 2, (h - 4) / 2, 4, 4, lit, dim);
        break;
    case Type::Maximize: {
        box(p, 4, 4, w - 8, h - 8, isChecked() ? dim : lit, isChecked() ? lit : dim);
        break;
    }
    case Type::Close:
        for (int i = -4; i <= 4; ++i) {
            line({{i + 1, i}, {i + 1, -i}}, dim);
        }
        for (int i = -4; i <= 4; ++i) {
            line({{i, i}, {i - 1, i}, {i, -i}, {i - 1, -i}}, lit);
        }
        break;
    case Type::OnAllDesktops:
        fill(p, cx - 3, cy + 1, 9, 1, dim);
        fill(p, cx + 1, cy - 3, 1, 9, dim);
        fill(p, cx - 4, cy, 9, 1, lit);
        fill(p, cx, cy - 4, 1, 9, lit);
        break;
    case Type::Shade:
        box(p, cx - 6, cy - 6, 12, 4, isChecked() ? dim : lit, isChecked() ? lit : dim);
        break;
    case Type::KeepAbove:
    case Type::KeepBelow:
        for (int i = 0; i < 5; ++i) {
            const int y = type() == Type::KeepAbove ? cy - 3 + i : cy + 3 - i;
            fill(p, cx - i - 1, y, 2 * i + 2, 1, lit);
            fill(p, cx + i, y, 1, 1, dim);
        }
        break;
    case Type::ContextHelp:
        p->setPen(s.text);
        p->setFont(m_frame->settings()->font());
        p->drawText(QRectF(0, 0, w, h), Qt::AlignCenter, QStringLiteral("?"));
        break;
    default:
        break;
    }
    p->restore();
}

K_PLUGIN_FACTORY_WITH_JSON(CdeFrameFactory, "cdeframe.json", registerPlugin<Frame>();)
#include "cdeframe.moc"
