"""Home world map - the hub.

Six 'lands' (one per stage) float as islands in the sky. Unlocked lands show
their progress; locked lands are dimmed and wear a padlock. Buttons reach the
Rewards Room, letter tracing and the daily goal. Reading Rabbit greets the child.
"""
from __future__ import annotations

from kivy.clock import Clock
from kivy.metrics import dp

from .. import config
from ..core.voice_lines import NAV_LINES
from ..ui import sky
from ..ui.assets import character_image, ui_image
from ..ui.widgets import BigButton, Mascot
from .base import BaseScreen, app


class HomeMapScreen(BaseScreen):
    title = "ReadingLand"
    bg_image_key = None   # the sky IS the map now; see ui/sky.py

    # Two loose rows of three, read left to right as the journey.
    ISLAND_SPOTS = [(0.15, 0.70), (0.40, 0.66), (0.65, 0.70),
                    (0.27, 0.30), (0.52, 0.26), (0.76, 0.30)]

    def build(self):
        self.back_btn.icon = "switch"

        self.rewards_btn = BigButton(text="Treasures", size=(dp(230), dp(88)),
                                     size_hint=(None, None), font_size=dp(28),
                                     pos_hint={"x": 0.015, "y": 0.03},
                                     bg_color=list(config.PALETTE["sun"]),
                                     on_tap=lambda *_: app().go("rewards"))
        self.content.add_widget(self.rewards_btn)

        char = app().content.character("reading_rabbit") if app() else {"id": "reading_rabbit"}
        self.mascot = Mascot(char=char, cloud=True, size_hint=(0.14, 0.26),
                             pos_hint={"center_x": 0.88, "y": 0.52})
        self.content.add_widget(self.mascot)

        self.islands = []
        self._island_ev = None

    def on_back(self):
        app().go("profiles")

    def refresh(self):
        if not app().session.profile:
            app().go("profiles")
            return
        prof = app().session.profile
        self.title_lbl.text = f"Hi, {prof.name}!"
        self.mascot._img.source = character_image(prof.avatar) or character_image("reading_rabbit")
        self.mascot.idle()
        self._build_path()
        goal = app().session.daily_goal()
        if goal["complete"] and not goal["chest_claimed"]:
            self.rewards_btn.text = "Open chest!"
        else:
            self.rewards_btn.text = f"Treasures {goal['done']}/{goal['goal']}"
        self.later(lambda: self.mascot.say(NAV_LINES["greet_home"], key="greet_home"), 0.4)

    def on_pre_leave(self, *args):
        if self._island_ev is not None:
            self._island_ev.cancel()
            self._island_ev = None
        super().on_pre_leave(*args)

    def _build_path(self):
        for isl in self.islands:
            self.content.remove_widget(isl)
        self.islands = []
        session = app().session
        for n, stage in enumerate(config.STAGES):
            sid = stage["id"]
            summ = session.stage_summary(sid)
            cx, cy = self.ISLAND_SPOTS[n % len(self.ISLAND_SPOTS)]
            isl = sky.Perched(art=sky.land_art(stage["key"]) or None,
                              cxf=cx, cyf=cy, label=stage["title"], phase=n * 1.13,
                              which=(n % 2) + 1, dim=not summ.unlocked,
                              progress=summ.ratio if summ.unlocked else None,
                              progress_color=config.STAGE_COLORS[sid],
                              badge=None if summ.unlocked else "lock",
                              label_size=dp(26),
                              on_tap=self._make_open(sid, summ.unlocked))
            isl.stage_id = sid
            self.content.add_widget(isl)
            self.islands.append(isl)
        trace_open = session.progress.is_unlocked(session.pid, 2)
        trace = sky.Perched(art=ui_image("icon_trace"), cxf=0.92, cyf=0.17,
                            label="Trace", phase=7.0, which=2, dim=not trace_open,
                            label_size=dp(22), on_tap=self._make_open_tracing(trace_open))
        trace.scale = 0.6
        self.content.add_widget(trace)
        self.islands.append(trace)
        self._t = 0.0
        self._float(0)
        if self._island_ev is None:
            self._island_ev = Clock.schedule_interval(self._float, 1 / 30.0)

    def _float(self, dt):
        from ..ui.particles import calm
        self._t = getattr(self, "_t", 0.0) + (0 if calm() else dt)
        size = min(self.width * 0.13, self.height * 0.2)
        for isl in self.islands:
            isl.wpx = size * getattr(isl, "scale", 1.0)
            isl.step(self._t, self.width, self.height)

    def _make_open_tracing(self, unlocked):
        def handler(tile):
            if unlocked:
                app().go("tracing")
            else:
                app().audio.play_sfx("locked")
                self.mascot.say(NAV_LINES["locked_tracing"], key="locked_tracing",
                                kind="encourage")
        return handler

    def _make_open(self, stage_id, unlocked):
        def handler(tile):
            if unlocked:
                app().open_stage(stage_id)
            else:
                app().audio.play_sfx("locked")
                self.mascot.say(NAV_LINES["locked_stage"], key="locked_stage",
                                kind="encourage")
        return handler
