"""Reusable, chunky, child-friendly widgets.

All interactive widgets are oversized (>= MIN_TOUCH_TARGET_DP), bounce on press
and trigger a sound effect, so *every tap creates animation + sound + visual
response* per the design brief.
"""
from __future__ import annotations

import math
import os
from typing import Callable, Optional

from kivy.animation import Animation
from kivy.clock import Clock
from kivy.core.image import Image as CoreImage
from kivy.graphics import (BorderImage, Color, Ellipse, PopMatrix, PushMatrix,
                            Rotate, RoundedRectangle, Scale, Translate,
                            Triangle)
from kivy.metrics import dp
from kivy.properties import ListProperty, NumericProperty, StringProperty
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.image import Image as KivyImage
from kivy.uix.label import Label
from kivy.uix.widget import Widget

from .. import config
from . import theme
from .assets import content_icon, ui_image


def app():
    from kivy.app import App
    return App.get_running_app()


def _is_emoji(text: str) -> bool:
    return any(ord(c) >= 0x2190 for c in text)


def _font_for(text: str) -> str:
    if _is_emoji(text) and theme.register_fonts():
        return theme.EMOJI_FONT_NAME
    return theme.font()


def texture(path: str):
    return CoreImage(path, mipmap=True).texture


def felt_tint(color):
    """Map a card colour onto the cream felt texture."""
    cream = config.PALETTE["cream"]
    if all(abs(color[i] - cream[i]) < 0.02 for i in range(3)):
        return (1, 1, 1, color[3] if len(color) > 3 else 1)
    # Lighten strong colours so text stays readable on them.
    r, g, b = (0.35 + 0.65 * c for c in color[:3])
    return (r, g, b, color[3] if len(color) > 3 else 1)


def felt_surface(color=(1, 1, 1, 1)):
    """Create (Color, BorderImage) for a nine-slice felt panel in the current
    canvas context."""
    c = Color(*color)
    tex = texture(ui_image("felt_card"))
    b = BorderImage(texture=tex, border=(110, 110, 110, 110),
                    display_border=(dp(34),) * 4)
    return c, b


def place_felt(b, pos, size):
    d = min(dp(34), size[0] / 2.2, size[1] / 2.2)
    b.display_border = (d, d, d, d)
    b.pos = pos
    b.size = size


def text_label(text="", size=None, color=None, **kw):
    kw.setdefault("halign", "center")
    kw.setdefault("valign", "middle")
    lbl = Label(text=text, font_size=size or theme.FONT_BODY, bold=True,
                color=color or config.PALETTE["ink"], font_name=theme.font(), **kw)
    lbl.bind(size=lambda w, s: setattr(w, "text_size", s))
    return lbl


# --------------------------------------------------------------------------- #
class RoundedCard(BoxLayout):
    """BoxLayout on a soft felt panel with a drop shadow and bounce scale."""

    bg_color = ListProperty(list(config.PALETTE["cream"]))
    bg_image  = StringProperty("")   # painted art fills the card (prototype look)
    radius    = NumericProperty(dp(28))
    _bounce   = NumericProperty(1.0)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        with self.canvas.before:
            PushMatrix()
            self._gscale = Scale(x=1, y=1, z=1)
            self._shadow_color = Color(*config.PALETTE["shadow"])
            self._shadow = RoundedRectangle(radius=[self.radius])
            self._bg_color_inst, self._bg = felt_surface(felt_tint(self.bg_color))
            self._art_color = Color(1, 1, 1, 0)
            self._art = RoundedRectangle(radius=[self.radius])
        with self.canvas.after:
            PopMatrix()
        self.bind(pos=self._sync, size=self._sync, bg_color=self._sync_color,
                  bg_image=self._sync_image,
                  _bounce=self._update_scale, center=self._update_scale)
        if self.bg_image:
            self._sync_image()
        self._sync()

    def _sync_image(self, *_):
        if self.bg_image:
            self._art.texture = texture(self.bg_image)
            self._art_color.rgba = (1, 1, 1, 1)
            self._bg_color_inst.rgba = (0, 0, 0, 0)
        else:
            self._art_color.rgba = (0, 0, 0, 0)
            self._sync_color()

    def _sync(self, *_):
        off = dp(6)
        self._shadow.pos = (self.x + dp(4), self.y - off)
        self._shadow.size = (max(0, self.width - dp(8)), self.height)
        self._shadow.radius = [self.radius]
        place_felt(self._bg, self.pos, self.size)
        self._art.pos = self.pos
        self._art.size = self.size
        self._art.radius = [self.radius]
        self._update_scale()

    def _sync_color(self, *_):
        if self.bg_image:
            self._art_color.rgba = self.bg_color
        else:
            self._bg_color_inst.rgba = felt_tint(self.bg_color)

    def _update_scale(self, *_):
        self._gscale.x = self._bounce
        self._gscale.y = self._bounce
        self._gscale.origin = (self.center_x, self.center_y, 0)


class Bubble(RoundedCard):
    """A felt speech bubble holding one line of text."""

    def __init__(self, text="", font_size=None, **kwargs):
        kwargs.setdefault("padding", [dp(22), dp(8)])
        super().__init__(**kwargs)
        self.label = text_label(text, font_size or theme.FONT_HEADING)
        self.add_widget(self.label)


# --------------------------------------------------------------------------- #
def _pill_for(color):
    r, g, b = color[:3]
    if g > r and g > b:
        return "pill_mint"
    if r > 0.8 and g < 0.6:
        return "pill_coral"
    if r > 0.8 and g > 0.6 and b < 0.5:
        return "pill_gold"
    return None


class BigButton(ButtonBehavior, Label):
    """Large felt button with bounce pop on press."""

    bg_color  = ListProperty(list(config.PALETTE["mint"]))
    radius    = NumericProperty(dp(32))
    sfx       = StringProperty("pop")
    btn_image = StringProperty("")
    _bounce   = NumericProperty(1.0)

    def __init__(self, on_tap: Optional[Callable] = None, **kwargs):
        kwargs.setdefault("font_size", theme.FONT_HEADING)
        kwargs.setdefault("color", config.PALETTE["ink"])
        kwargs.setdefault("bold", True)
        kwargs.setdefault("font_name", theme.font())
        kwargs.setdefault("halign", "center")
        kwargs.setdefault("valign", "middle")
        super().__init__(**kwargs)
        self._on_tap = on_tap
        self.size_hint = kwargs.get("size_hint", (None, None))
        if self.size_hint == (None, None):
            self.size = kwargs.get("size", (dp(220), theme.touch_size()))
        with self.canvas.before:
            PushMatrix()
            self._gscale = Scale(x=1, y=1, z=1)
            self._shadow_c = Color(*config.PALETTE["shadow"])
            self._shadow = RoundedRectangle(radius=[self.radius])
            self._bg_c, self._bg = felt_surface()
            self._img_c = Color(1, 1, 1, 0)
            self._img_rect = BorderImage(border=(0, 0, 0, 0))
        with self.canvas.after:
            PopMatrix()
        self.bind(pos=self._sync, size=self._sync, bg_color=self._sync,
                  btn_image=self._sync,
                  _bounce=self._update_scale, center=self._update_scale)
        self._sync()

    def _sync(self, *_):
        off = dp(5)
        self._shadow.pos = (self.x + dp(8), self.y - off)
        self._shadow.size = (max(0, self.width - dp(16)), self.height)
        self._shadow.radius = [min(self.height / 2, dp(40))]
        src = self.btn_image
        if not src:
            pill = _pill_for(self.bg_color)
            src = ui_image(pill) if pill else ""
        if src and os.path.exists(src):
            tex = texture(src)
            self._img_rect.texture = tex
            cap = int(tex.height * 0.5)
            dcap = min(self.height * 0.5, self.width / 2.2)
            self._img_rect.border = (0, cap, 0, cap)
            self._img_rect.display_border = (0, dcap, 0, dcap)
            self._img_rect.pos = self.pos
            self._img_rect.size = self.size
            self._img_c.rgba = (1, 1, 1, 1)
            self._bg_c.rgba = (0, 0, 0, 0)
        else:
            self._img_c.rgba = (0, 0, 0, 0)
            self._bg_c.rgba = felt_tint(self.bg_color)
            place_felt(self._bg, self.pos, self.size)
        self.text_size = (max(1, self.width - dp(24)), self.height)
        self._update_scale()

    def _update_scale(self, *_):
        self._gscale.x = self._bounce
        self._gscale.y = self._bounce
        self._gscale.origin = (self.center_x, self.center_y, 0)

    def on_press(self):
        a = app()
        if a and getattr(a, "audio", None):
            a.audio.play_sfx(self.sfx)
        Animation.cancel_all(self, "_bounce")
        Animation(_bounce=0.88, d=0.07, t="out_quad").start(self)

    def on_release(self):
        Animation.cancel_all(self, "_bounce")
        (Animation(_bounce=1.1, d=0.1, t="out_quad") +
         Animation(_bounce=1.0, d=0.14, t="out_bounce")).start(self)
        if self._on_tap:
            self._on_tap(self)


# --------------------------------------------------------------------------- #
class ShapeWidget(Widget):
    """Draws a primitive shape (circle/square/triangle/star/heart) in a colour."""

    shape = StringProperty("circle")
    fill  = ListProperty(list(config.PALETTE["coral"]))

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.bind(pos=self._draw, size=self._draw, shape=self._draw, fill=self._draw)
        self._draw()

    def _draw(self, *_):
        self.canvas.clear()
        with self.canvas:
            Color(*self.fill)
            cx, cy = self.center
            w, h = self.width, self.height
            s = min(w, h) * 0.8
            if self.shape == "circle":
                Ellipse(pos=(cx - s / 2, cy - s / 2), size=(s, s))
            elif self.shape == "square":
                RoundedRectangle(pos=(cx - s / 2, cy - s / 2), size=(s, s), radius=[dp(10)])
            elif self.shape == "triangle":
                Triangle(points=[cx - s / 2, cy - s / 2, cx + s / 2, cy - s / 2, cx, cy + s / 2])
            elif self.shape == "star":
                self._star(cx, cy, s / 2)
            elif self.shape == "heart":
                self._heart(cx, cy, s)
            else:
                Ellipse(pos=(cx - s / 2, cy - s / 2), size=(s, s))

    def _star(self, cx, cy, r):
        pts = []
        for i in range(10):
            ang = math.pi / 2 + i * math.pi / 5
            rad = r if i % 2 == 0 else r * 0.45
            pts += [cx + rad * math.cos(ang), cy + rad * math.sin(ang)]
        for i in range(0, 18, 2):
            Triangle(points=[cx, cy, pts[i], pts[i + 1],
                             pts[(i + 2) % 20], pts[(i + 3) % 20]])

    def _heart(self, cx, cy, s):
        r = s * 0.25
        Ellipse(pos=(cx - r * 1.1, cy), size=(r * 1.4, r * 1.4))
        Ellipse(pos=(cx - r * 0.3, cy), size=(r * 1.4, r * 1.4))
        Triangle(points=[cx - r * 1.05, cy + r * 0.5,
                         cx + r * 1.05, cy + r * 0.5,
                         cx, cy - s * 0.45])


# --------------------------------------------------------------------------- #
class Mascot(FloatLayout):
    """A cast member. Motion is applied as a canvas transform, so hops and
    breathing never fight the layout that placed the mascot."""

    char_id    = StringProperty("reading_rabbit")
    body_color = ListProperty(list(config.PALETTE["bubblegum"]))
    emoji      = StringProperty("")
    hop        = NumericProperty(0)
    squash     = NumericProperty(1.0)
    tilt       = NumericProperty(0)

    def __init__(self, char: Optional[dict] = None, cloud: bool = False, **kwargs):
        super().__init__(**kwargs)
        self._cloud_img = None
        self._idle = None
        if char:
            self.char_id = char.get("id", self.char_id)
            col = char.get("color")
            if col:
                self.body_color = list(config.hex_rgba(col))

        from .assets import character_image
        self._image_path = character_image(self.char_id)
        from . import sky as _sky
        if cloud and _sky.wool_path(1):
            self._cloud_img = KivyImage(source=_sky.wool_path(1), fit_mode="contain",
                                        size_hint=(None, None), mipmap=True)
            self.add_widget(self._cloud_img)
            self.bind(pos=self._place_cloud, size=self._place_cloud)
            self._cloud_img.bind(texture=self._place_cloud)
        self._img = KivyImage(source=self._image_path or "", fit_mode="contain",
                              mipmap=True,
                              pos_hint={"center_x": 0.5, "y": 0.12 if cloud else 0},
                              size_hint=(1, 0.88 if cloud else 1))
        with self._img.canvas.before:
            PushMatrix()
            self._tr = Translate()
            self._rot = Rotate()
            self._sc = Scale()
        with self._img.canvas.after:
            PopMatrix()
        self.add_widget(self._img)
        self.bind(hop=self._xf, squash=self._xf, tilt=self._xf)
        self._img.bind(pos=self._xf, size=self._xf)

    def _xf(self, *_):
        img = self._img
        origin = (img.center_x, img.y, 0)
        self._tr.y = self.hop
        self._rot.origin = origin
        self._rot.angle = self.tilt
        self._sc.origin = origin
        self._sc.y = self.squash
        self._sc.x = 2 - self.squash

    def _place_cloud(self, *_):
        img = self._cloud_img
        if img is None or not img.texture:
            return
        w = min(self.width * 1.15, self.height * 0.95)
        img.size = (w, w * img.texture.height / img.texture.width)
        img.center = (self.center_x, self.y + self.height * 0.1)

    def idle(self):
        from .particles import calm
        if calm():
            if self._idle is not None:
                self._idle.cancel(self)
                self._idle = None
                self.squash = 1.0
            return
        if self._idle is not None:
            return
        self._idle = (Animation(squash=1.025, d=1.2, t="in_out_sine")
                      + Animation(squash=1.0, d=1.2, t="in_out_sine"))
        self._idle.repeat = True
        self._idle.start(self)

    def react(self, kind: str = "happy"):
        Animation.cancel_all(self, "hop", "tilt")
        if kind == "happy" and self.char_id == "benny_bear":
            anim = (Animation(tilt=-5, d=0.08) + Animation(tilt=5, d=0.08)
                    + Animation(tilt=-5, d=0.08) + Animation(tilt=0, d=0.08))
        elif kind == "happy" and self.char_id == "penny_penguin":
            anim = (Animation(tilt=12, hop=dp(14), d=0.16, t="out_quad")
                    + Animation(tilt=-8, d=0.14) + Animation(tilt=0, hop=0, d=0.16, t="out_bounce"))
        elif kind == "talk" and self.char_id == "ollie_owl":
            anim = Animation(tilt=7, d=0.25, t="in_out_sine") + Animation(tilt=0, d=0.3, t="in_out_sine")
        elif kind == "celebrate" and self.char_id == "milo_monkey":
            anim = (Animation(hop=dp(50), tilt=15, d=0.2, t="out_quad")
                    + Animation(hop=0, tilt=-15, d=0.2) + Animation(hop=dp(30), tilt=10, d=0.15)
                    + Animation(hop=0, tilt=0, d=0.2, t="out_bounce"))
        elif kind == "encourage":
            anim = (Animation(tilt=6, d=0.15) + Animation(tilt=-6, d=0.2)
                    + Animation(tilt=0, d=0.15))
        elif kind == "celebrate":
            anim = (Animation(hop=dp(46), tilt=8, d=0.18, t="out_back")
                    + Animation(hop=0, tilt=0, d=0.25, t="out_bounce")
                    + Animation(hop=dp(26), d=0.14, t="out_quad")
                    + Animation(hop=0, d=0.2, t="out_bounce"))
        elif kind == "talk":
            anim = Animation(hop=dp(8), d=0.1) + Animation(hop=0, d=0.14)
        else:
            anim = (Animation(hop=dp(28), d=0.14, t="out_back")
                    + Animation(hop=0, d=0.22, t="out_bounce"))
        anim.start(self)

    def say(self, text: str, key: Optional[str] = None, kind: str = "talk"):
        a = app()
        if a and getattr(a, "audio", None):
            a.audio.narrate(text, key=key)
        self.react(kind)


# --------------------------------------------------------------------------- #
class GlyphTile(ButtonBehavior, RoundedCard):
    """Tappable tile showing a big glyph and/or a plush cutout."""

    glyph       = StringProperty("A")
    emoji       = StringProperty("")
    image       = StringProperty("")   # optional plush cutout; replaces the emoji
    glyph_color = ListProperty(list(config.PALETTE["ink"]))

    def __init__(self, on_tap: Optional[Callable] = None, **kwargs):
        super().__init__(**kwargs)
        self.orientation = "vertical"
        self.padding = dp(14)
        self._on_tap = on_tap
        self._img = KivyImage(source=self.image, fit_mode="contain",
                              mipmap=True, size_hint_y=0.72)
        self._emoji_lbl = Label(
            text=self.emoji, font_size=dp(40), size_hint_y=0.45,
            color=config.PALETTE["ink"], font_name=_font_for(self.emoji),
            halign="center", valign="middle", shorten=True, shorten_from="right",
        )
        self._glyph_lbl = Label(
            text=self.glyph, font_size=theme.FONT_DISPLAY, bold=True,
            color=self.glyph_color, size_hint_y=0.55,
            font_name=_font_for(self.glyph),
            halign="center", valign="middle",
        )
        self._emoji_lbl.bind(size=lambda w, s: setattr(w, "text_size", s))
        self._glyph_lbl.bind(size=lambda w, s: setattr(w, "text_size", s))
        self.add_widget(self._img)
        self.add_widget(self._emoji_lbl)
        self.add_widget(self._glyph_lbl)
        self.bind(glyph=self._on_glyph, emoji=self._on_emoji, image=self._on_image,
                  glyph_color=lambda *_: setattr(self._glyph_lbl, "color", self.glyph_color),
                  size=self._scale)
        self._apply_image()

    def _apply_image(self, *_):
        has = bool(self.image)
        has_glyph = bool(self.glyph.strip())
        has_emoji = bool(self.emoji.strip()) and not has
        self._img.source = self.image
        self._img.opacity = 1 if has else 0
        self._emoji_lbl.opacity = 1 if has_emoji else 0
        self._glyph_lbl.opacity = 1 if has_glyph else 0
        if has:
            gy = 0.3 if has_glyph else 0.0001
            self._img.size_hint_y = 1.0 - gy
            self._emoji_lbl.size_hint_y = 0.0001
            self._glyph_lbl.size_hint_y = gy
        else:
            self._img.size_hint_y = 0.0001
            self._emoji_lbl.size_hint_y = 0.4 if has_emoji else 0.0001
            self._glyph_lbl.size_hint_y = 0.6 if has_emoji else 1
        self._scale()

    def _on_image(self, *_):
        self._apply_image()

    def _on_glyph(self, *_):
        self._glyph_lbl.text = self.glyph
        self._glyph_lbl.font_name = _font_for(self.glyph)
        self._apply_image()

    def _on_emoji(self, *_):
        self._emoji_lbl.text = self.emoji
        self._emoji_lbl.font_name = _font_for(self.emoji)
        self._apply_image()

    def _scale(self, *_):
        avail_h = max(1, self.height - dp(28)) * self._glyph_lbl.size_hint_y
        avail_w = max(1, self.width - dp(36))
        n = max(1, len(self.glyph.strip()))
        size = min(avail_h * 0.62, avail_w / (0.68 * n), dp(190))
        self._glyph_lbl.font_size = getattr(self, "fixed_font", None) or max(dp(14), size)
        cap = self.height * 0.22
        cn = max(1, len(self.emoji.strip()))
        if cn > 2:
            cap = min(cap, avail_w / (0.62 * cn))
        self._emoji_lbl.font_size = max(dp(14), cap)

    def on_press(self):
        a = app()
        if a and getattr(a, "audio", None):
            a.audio.play_sfx("tap")
        Animation.cancel_all(self, "_bounce")
        Animation(_bounce=0.9, d=0.06, t="out_quad").start(self)

    def on_release(self):
        Animation.cancel_all(self, "_bounce")
        (Animation(_bounce=1.08, d=0.09, t="out_quad") +
         Animation(_bounce=1.0, d=0.12, t="out_bounce")).start(self)
        if self._on_tap:
            self._on_tap(self)

    def flash(self, color):
        original = getattr(self, "_rest", None) or list(self.bg_color)
        self._rest = original
        Animation.cancel_all(self, "bg_color")
        self.bg_color = list(color)
        Animation(bg_color=original, d=0.6).start(self)

    def wiggle(self):
        (Animation(_bounce=1.06, d=0.12) + Animation(_bounce=1.0, d=0.18)).start(self)


# --------------------------------------------------------------------------- #
class ChunkyProgressBar(Widget):
    value     = NumericProperty(0.0)
    bar_color = ListProperty(list(config.PALETTE["mint"]))

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        with self.canvas:
            Color(1, 0.97, 0.91, 0.85)
            self._track = RoundedRectangle(radius=[dp(14)])
            self._fill_c = Color(*self.bar_color)
            self._fill = RoundedRectangle(radius=[dp(14)])
            Color(1, 1, 1, 0.35)
            self._shine = RoundedRectangle(radius=[dp(4)])
        self.bind(x=self._sync, y=self._sync, size=self._sync, value=self._sync, bar_color=self._recolor)

    def _recolor(self, *_):
        self._fill_c.rgba = self.bar_color

    def _sync(self, *_):
        r = self.height / 2
        self._track.pos = self.pos
        self._track.size = self.size
        self._track.radius = [r]
        v = max(0.0, min(1.0, self.value))
        inset = dp(3)
        w = (self.width - 2 * inset) * v
        h = max(0, self.height - 2 * inset)
        if v > 0:
            w = max(w, h)
        self._fill.pos = (self.x + inset, self.y + inset)
        self._fill.size = (w, h)
        self._fill.radius = [h / 2]
        self._shine.pos = (self.x + inset + h / 2, self.y + inset + h * 0.6)
        self._shine.size = (max(0, w - h), h * 0.2)


# --------------------------------------------------------------------------- #
class StarCounter(RoundedCard):
    count = NumericProperty(0)

    def __init__(self, **kwargs):
        super().__init__(orientation="horizontal", spacing=dp(4),
                         padding=[dp(10), dp(6)], **kwargs)
        self._star = KivyImage(source=content_icon("star") or "", fit_mode="contain",
                               mipmap=True, size_hint=(None, 1), width=dp(52))
        self._num = text_label("0", theme.FONT_HEADING)
        self.add_widget(self._star)
        self.add_widget(self._num)
        self.bind(count=lambda *_: setattr(self._num, "text", str(self.count)))

    def bump(self, amount: int):
        self.count += amount
        (Animation(_bounce=1.15, d=0.12) + Animation(_bounce=1.0, d=0.2)).start(self)


# --------------------------------------------------------------------------- #
class WordLine(RoundedCard):
    """A sentence on felt whose words light up one at a time as they are read."""

    def __init__(self, highlight=None, max_font=None, **kwargs):
        kwargs.setdefault("padding", [dp(20), dp(8)])
        super().__init__(orientation="horizontal", **kwargs)
        self.highlight = highlight or config.PALETTE["coral"]
        self.max_font = max_font or dp(56)
        self.words = []
        self.labels = []
        self._events = []
        self._font = self.max_font
        self.bind(size=self._fit)

    def set_words(self, words):
        self.stop()
        self.clear_widgets()
        merged = []
        for w in words:
            if merged and not any(c.isalnum() for c in w):
                merged[-1] += w
            else:
                merged.append(w)
        self.words = merged
        self.labels = []
        self.add_widget(Widget(size_hint_x=1))
        for w in merged:
            lbl = Label(text=w, bold=True, font_name=theme.font(),
                        color=config.PALETTE["ink"], size_hint_x=None)
            self.add_widget(lbl)
            self.labels.append(lbl)
        self.add_widget(Widget(size_hint_x=1))
        self._fit()

    def on_touch_down(self, touch):
        if self.collide_point(*touch.pos):
            for word, lbl in zip(self.words, self.labels):
                if lbl.collide_point(*touch.pos):
                    audio = app().audio if app() else None
                    if audio:
                        key = "".join(ch for ch in word.lower() if ch.isalpha())
                        audio.narrate(word, key=key or None)
                    return True
        return super().on_touch_down(touch)

    def mark_reading(self, matched, missed, final=True):
        """Color words the child read and words that still need another try.

        Karaoke timers are cancelled first. Otherwise a read-along that is
        still finishing paints the scored words back to plain ink.
        While the child is still speaking, only the words already heard turn
        mint. Missed words turn coral after the reading ends.
        """
        self.stop()
        matched_left = list(matched)
        missed_left = list(missed)
        for word, lbl in zip(self.words, self.labels):
            key = "".join(ch for ch in word.lower() if ch.isalpha() or ch == "'")
            if key and matched_left and key == matched_left[0]:
                lbl.color = config.PALETTE["mint"]
                matched_left.pop(0)
            elif final and key and key in missed_left:
                lbl.color = config.PALETTE["coral"]
                missed_left.remove(key)
            else:
                lbl.color = config.PALETTE["ink"]

    def _fit(self, *_):
        if not self.words:
            return
        from kivy.core.text import Label as CoreLabel
        avail = max(1, self.width - dp(60))
        probe = CoreLabel(font_size=100, font_name=theme.font(), bold=True)
        widths = [probe.get_extents(w)[0] for w in self.words]
        gap = 32
        total = sum(widths) + gap * len(widths)
        self._font = max(dp(16), min(self.max_font, 100 * avail / max(1, total),
                                     (self.height - dp(16)) * 0.7))
        k = self._font / 100
        for wd, lbl in zip(widths, self.labels):
            lbl.font_size = self._font
            lbl.width = (wd + gap) * k

    def stop(self):
        for ev in self._events:
            ev.cancel()
        self._events = []
        for lbl in self.labels:
            Animation.cancel_all(lbl)
            lbl.color = config.PALETTE["ink"]
            lbl.font_size = self._font

    def read(self, on_done=None):
        self.stop()
        audio = app().audio
        delay = 0.0
        for w, lbl in zip(self.words, self.labels):
            path = audio.word_path(w)
            dur = min(1.1, max(0.5, audio.clip_length(path) * 0.8)) if path else 0.5

            def step(dt, lbl=lbl, w=w, dur=dur):
                lbl.color = self.highlight
                (Animation(font_size=self._font * 1.18, d=0.12)
                 + Animation(font_size=self._font, d=0.25)).start(lbl)
                audio.narrate(w, key=None)
                self._events.append(Clock.schedule_once(
                    lambda _dt: setattr(lbl, "color", config.PALETTE["ink"]), dur * 0.9))
            self._events.append(Clock.schedule_once(step, delay))
            delay += dur
        if on_done:
            self._events.append(Clock.schedule_once(lambda dt: on_done(), delay))
