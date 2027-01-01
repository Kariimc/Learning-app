"""Splash / welcome screen. Big logo, dancing mascot, 'tap anywhere to start'."""
from __future__ import annotations

from kivy.animation import Animation
from kivy.metrics import dp
from kivy.uix.label import Label

from .. import config
from ..ui import particles, sky, theme
from ..ui.widgets import Bubble, Mascot
from .base import BaseScreen, app

_LOGO = "".join(
    f"[color={c}]{ch}[/color]"
    for ch, c in zip("ReadingLand", ["E8505B", "F08A24", "D9A400", "2FA866", "2E8FD0",
                                     "8A4FD6", "E0568F", "E8505B", "F08A24", "2FA866", "2E8FD0"])
)


class SplashScreen(BaseScreen):
    show_topbar = False

    def build(self):
        self.friends = []
        for i, (key, x, y) in enumerate([("alphabet", 0.13, 0.58), ("stories", 0.87, 0.6),
                                         ("phonics", 0.2, 0.27), ("words", 0.8, 0.28)]):
            f = sky.Perched(art=sky.land_art(key), cxf=x, cyf=y, phase=i * 1.4,
                            which=i % 2 + 1)
            self.content.add_widget(f)
            self.friends.append(f)

        self.logo = Label(text=_LOGO, markup=True, font_size=dp(96), bold=True,
                          font_name=theme.font(), color=(1, 1, 1, 1),
                          outline_color=(1, 0.98, 0.93, 1), outline_width=max(2, int(dp(5))),
                          pos_hint={"center_x": 0.5, "center_y": 0.87})
        self.content.add_widget(self.logo)

        self.tagline = Label(text="From pictures to stories!", font_size=dp(34), bold=True,
                             font_name=theme.font(), color=config.PALETTE["ink"],
                             outline_color=(1, 0.97, 0.9, 1), outline_width=max(1, int(dp(2))),
                             pos_hint={"center_x": 0.5, "center_y": 0.76})
        self.content.add_widget(self.tagline)

        char = app().content.character("reading_rabbit") if app() else {"id": "reading_rabbit"}
        self.mascot = Mascot(char=char, cloud=True, size_hint=(0.36, 0.44),
                             pos_hint={"center_x": 0.5, "y": 0.24})
        self.content.add_widget(self.mascot)

        self.tap_lbl = Bubble("Tap anywhere to start!", font_size=dp(36),
                              size_hint=(None, None), size=(dp(480), dp(80)),
                              pos_hint={"center_x": 0.5, "y": 0.05})
        self.content.add_widget(self.tap_lbl)

    def on_pre_enter(self, *args):
        super().on_pre_enter(*args)
        self.mascot.idle()
        self.later(lambda: self.mascot.say("Hello, my dear!", key="hello", kind="happy"), 0.4)
        Animation.cancel_all(self.tap_lbl)
        pulse = (Animation(_bounce=1.06, d=0.7, t="in_out_sine")
                 + Animation(_bounce=1.0, d=0.7, t="in_out_sine"))
        pulse.repeat = True
        pulse.start(self.tap_lbl)
        self.later(lambda: particles.rising_bubbles(self.effects, 10), 0.2)
        self._t = 0.0
        self._drift_clouds(0)

    def _drift_clouds(self, dt):
        super()._drift_clouds(dt)
        self._t = getattr(self, "_t", 0.0) + dt
        size = min(self.width * 0.11, self.height * 0.17)
        for f in getattr(self, "friends", []):
            f.wpx = size
            f.step(self._t, self.width, self.height)

    def on_touch_down(self, touch):
        if self.collide_point(*touch.pos):
            app().audio.play_sfx("pop")
            app().go("profiles")
            return True
        return super().on_touch_down(touch)
