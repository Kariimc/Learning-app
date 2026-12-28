"""Particle / celebration effects: confetti, stars, bubbles, balloons.

These are deliberately lightweight - a handful of animated ``Widget`` tokens that
add themselves to a parent layout, animate, then remove themselves. The brief
calls for confetti, bubbles, stars and balloons on wins; this module is the
single place that produces them so every screen celebrates consistently.
"""
from __future__ import annotations

import random

from kivy.animation import Animation
from kivy.clock import Clock
from kivy.graphics import Color, Ellipse, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.widget import Widget

from .. import config

_CONFETTI_COLORS = [
    config.PALETTE["coral"], config.PALETTE["sun"], config.PALETTE["mint"],
    config.PALETTE["grape"], config.PALETTE["sky"], config.PALETTE["bubblegum"],
]


def calm() -> bool:
    """True when a grown-up has turned on reduced motion for this child."""
    from kivy.app import App
    a = App.get_running_app()
    s = getattr(a, "session", None)
    return bool(s and s.setting("reduce_motion", False))


class _Particle(Widget):
    def __init__(self, color, kind="rect", size=dp(16), **kwargs):
        super().__init__(size_hint=(None, None), size=(size, size), **kwargs)
        with self.canvas:
            Color(*color)
            if kind == "rect":
                self._g = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(3)])
            else:
                self._g = Ellipse(pos=self.pos, size=self.size)
        self.bind(x=self._sync, y=self._sync, size=self._sync)

    def _sync(self, *_):
        self._g.pos = self.pos
        self._g.size = self.size


def burst_confetti(parent, count: int = 36, origin=None):
    """Spray confetti from ``origin`` (defaults to top-centre of parent)."""
    if parent is None:
        return
    ox = origin[0] if origin else parent.center_x
    oy = origin[1] if origin else parent.top - dp(40)
    for _ in range(count):
        p = _Particle(random.choice(_CONFETTI_COLORS),
                      kind=random.choice(["rect", "ellipse"]),
                      size=dp(random.randint(10, 20)))
        p.center = (ox, oy)
        parent.add_widget(p)
        dx = random.uniform(-parent.width * 0.45, parent.width * 0.45)
        dy = random.uniform(-parent.height * 0.55, -dp(60))
        anim = Animation(center_x=ox + dx, center_y=oy + dy,
                         opacity=0.0, d=random.uniform(0.8, 1.5), t="out_quad")
        anim.bind(on_complete=lambda a, w=p: parent.remove_widget(w))
        anim.start(p)


def rising_bubbles(parent, count: int = 14):
    if parent is None or calm():
        return
    for _ in range(count):
        size = dp(random.randint(18, 44))
        p = _Particle((1, 1, 1, 0.35), kind="ellipse", size=size)
        p.center = (random.uniform(parent.x, parent.right), parent.y - size)
        parent.add_widget(p)
        anim = Animation(center_y=parent.top + size, opacity=0.0,
                         d=random.uniform(2.2, 4.0), t="in_out_sine")
        anim.bind(on_complete=lambda a, w=p: parent.remove_widget(w))
        anim.start(p)


def _sprite(path, size, color=(1, 1, 1, 1)):
    from kivy.uix.image import Image as KivyImage
    return KivyImage(source=path, fit_mode="contain", mipmap=True, color=color,
                     size_hint=(None, None), size=(size, size))


def float_balloons(parent, count: int = 6):
    if parent is None:
        return
    from .assets import effect_image
    path = effect_image("balloon")
    for _ in range(count):
        size = dp(random.randint(80, 120))
        b = _sprite(path, size, random.choice(_CONFETTI_COLORS))
        b.center = (random.uniform(parent.x + size, parent.right - size), parent.y - size)
        parent.add_widget(b)
        anim = Animation(center_y=parent.top + size,
                         center_x=b.center_x + random.uniform(-dp(60), dp(60)),
                         d=random.uniform(2.5, 4.0), t="out_sine")
        anim.bind(on_complete=lambda a, w=b: parent.remove_widget(w))
        anim.start(b)


def star_pop(parent, center, count: int = 8):
    if parent is None:
        return
    import math
    from .assets import content_icon
    path = content_icon("star")
    for i in range(count):
        size = dp(random.randint(30, 48))
        star = _sprite(path, size)
        star.center = center
        parent.add_widget(star)
        ang = 2 * math.pi * i / count + random.uniform(-0.2, 0.2)
        dist = random.uniform(dp(90), dp(170))
        anim = Animation(center_x=center[0] + dist * math.cos(ang),
                         center_y=center[1] + dist * math.sin(ang),
                         opacity=0.0, size=(dp(12), dp(12)),
                         d=random.uniform(0.7, 1.1), t="out_quad")
        anim.bind(on_complete=lambda a, w=star: parent.remove_widget(w))
        anim.start(star)


def celebrate(parent, big: bool = True):
    """One-call celebration combo used after correct answers / milestones."""
    if calm():
        burst_confetti(parent, count=10)
        return
    burst_confetti(parent, count=44 if big else 20)
    if big:
        float_balloons(parent, count=5)
        Clock.schedule_once(lambda dt: rising_bubbles(parent, 10), 0.1)
