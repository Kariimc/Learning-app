"""BaseScreen: living background + top bar shared by every screen.

The brief demands "no static screens", so the base paints an animated sky
(gradient + drifting clouds + lazy bubbles) behind all content. Subclasses add
their own widgets to ``self.content`` (a FloatLayout) on top.
"""
from __future__ import annotations

from kivy.animation import Animation
from kivy.clock import Clock
from kivy.graphics import Color, Rectangle
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.image import Image as KivyImage
from kivy.uix.screenmanager import Screen
from kivy.uix.widget import Widget

from .. import config
from ..ui import particles, sky
from ..ui.icons import IconButton
from ..ui.widgets import (Bubble, ChunkyProgressBar, Mascot, RoundedCard,
                          StarCounter, text_label)


def app():
    from kivy.app import App
    return App.get_running_app()


class BaseScreen(Screen):
    bg_top = config.PALETTE["sky"]
    bg_bottom = config.PALETTE["sky_deep"]
    bg_image_key = None          # set by subclasses to load a painted background
    show_topbar = True
    title = ""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        from ..ui.assets import background_image
        self._bg_source = background_image(self.bg_image_key) if self.bg_image_key else None
        self._clouds = []
        self._later = []
        with self.canvas.before:
            self._c_top = Color(*self.bg_top)
            self._rect_top = Rectangle()
        self.bind(pos=self._sync_bg, size=self._sync_bg)

        self.root_layout = FloatLayout()
        self.add_widget(self.root_layout)

        self.sky = None
        if self._bg_source:
            self.backdrop = KivyImage(source=self._bg_source, fit_mode="cover",
                                      mipmap=True, size_hint=(1, 1),
                                      pos_hint={"x": 0, "y": 0})
            self.root_layout.add_widget(self.backdrop)
            # A soft wash keeps the foreground readable over busy painted art.
            wash = Widget(size_hint=(1, 1), pos_hint={"x": 0, "y": 0})
            with wash.canvas:
                Color(1, 0.97, 0.92, 0.22)
                r = Rectangle()
            wash.bind(pos=lambda w, v: setattr(r, "pos", v),
                      size=lambda w, v: setattr(r, "size", v))
            self.root_layout.add_widget(wash)
            self.ambient = FloatLayout()
            self.root_layout.add_widget(self.ambient)
        elif sky.wool_path(1):
            self.sky = sky.ShaderSky(size_hint=(1, 1), pos_hint={"x": 0, "y": 0})
            self.root_layout.add_widget(self.sky)
            for i, (spd, yf, wpx) in enumerate(
                    [(dp(5), 0.84, dp(150)), (dp(4), 0.66, dp(135)),
                     (dp(9), 0.52, dp(165)), (dp(7), 0.30, dp(150)),
                     (dp(3), 0.42, dp(120)), (dp(6), 0.12, dp(145))]):
                c = sky.WoolCloud(speed=spd, yfrac=yf, width_px=wpx,
                                  which=(i % 2) + 1, opacity=0.75)
                self.root_layout.add_widget(c)
                self._clouds.append(c)

        # Content area.
        self.content = FloatLayout(size_hint=(1, 1), pos_hint={"x": 0, "y": 0})
        self.root_layout.add_widget(self.content)

        # Top bar (back + title + stars) sits above content.
        self.topbar = BoxLayout(
            orientation="horizontal", size_hint=(1, None), height=dp(100),
            pos_hint={"top": 1}, padding=[dp(16), dp(6)], spacing=dp(12),
        )
        self.back_btn = IconButton(
            icon="home", size=(dp(88), dp(88)),
            size_hint=(None, None), bg_color=list(config.PALETTE["cream"]),
            icon_color=list(config.PALETTE["grape"]),
            on_tap=lambda *_: self.on_back(),
        )
        self.title_box = RoundedCard(size_hint=(None, None), size=(dp(360), dp(68)),
                                     pos_hint={"center_y": 0.5}, padding=[dp(16), dp(4)])
        self.title_lbl = text_label(self.title, dp(36))
        self.title_box.add_widget(self.title_lbl)
        self.star_counter = StarCounter(size_hint=(None, None), size=(dp(170), dp(68)),
                                        pos_hint={"center_y": 0.5})
        if self.show_topbar:
            self.topbar.add_widget(self.back_btn)
            self.topbar.add_widget(Widget())
            self.topbar.add_widget(self.title_box)
            self.topbar.add_widget(Widget())
            self.topbar.add_widget(self.star_counter)
            self.root_layout.add_widget(self.topbar)

        # Effects layer always on top.
        self.effects = FloatLayout()
        self.root_layout.add_widget(self.effects)

        self.build()

    # ------------------------------------------------------------------ #
    # Lifecycle hooks for subclasses
    # ------------------------------------------------------------------ #
    def build(self):
        """Override: construct screen content into ``self.content``."""

    def refresh(self):
        """Override: re-read state when the screen is shown."""

    def later(self, fn, delay):
        """Run ``fn`` after ``delay`` unless the screen is left first."""
        ev = Clock.schedule_once(lambda dt: fn(), delay)
        self._later.append(ev)
        return ev

    def cancel_later(self):
        for ev in self._later:
            ev.cancel()
        self._later = []

    # ------------------------------------------------------------------ #
    def _sync_bg(self, *_):
        self._rect_top.pos = self.pos
        self._rect_top.size = self.size

    def on_pre_enter(self, *args):
        self.refresh()
        if self.show_topbar and getattr(app(), "session", None) and app().session.profile:
            self.star_counter.count = app().session.stars()
        if self.sky is not None:
            self._drift_clouds(0)
            if not particles.calm():
                self.sky.start()
                self._cloud_ev = Clock.schedule_interval(self._drift_clouds, 1 / 30.0)
        elif self._bg_source and not particles.calm():
            self._bubble_ev = Clock.schedule_interval(
                lambda dt: particles.rising_bubbles(self.ambient, 3), 6)

    def on_pre_leave(self, *args):
        self.cancel_later()
        for name in ("_cloud_ev", "_bubble_ev"):
            ev = getattr(self, name, None)
            if ev:
                ev.cancel()
                setattr(self, name, None)
        if self.sky is not None:
            self.sky.stop()
        a = app()
        if a and getattr(a, "audio", None):
            a.audio.stop_voice()

    def _drift_clouds(self, dt):
        for cloud in self._clouds:
            cloud.step(dt, self.width, self.height)

    # ------------------------------------------------------------------ #
    # Navigation helpers
    # ------------------------------------------------------------------ #
    def on_back(self):
        a = app()
        if a:
            a.go("home")

    def celebrate(self, big=True):
        particles.celebrate(self.effects, big=big)
        if big:
            app().audio.play_jingle()
            self._milo()

    def _milo(self):
        """Milo Monkey pops in for every big win."""
        if getattr(self, "GUIDE", None) == "milo_monkey" or self.name == "rewards":
            return
        milo = Mascot(char=app().content.character("milo_monkey"), cloud=True,
                      size_hint=(0.16, 0.26), pos_hint={"right": 1.2, "y": 0.08})
        self.effects.add_widget(milo)
        anim = (Animation(pos_hint={"right": 0.98, "y": 0.08}, d=0.35, t="out_back")
                + Animation(pos_hint={"right": 0.98, "y": 0.08}, d=1.2)
                + Animation(pos_hint={"right": 1.2, "y": 0.08}, d=0.3))
        anim.bind(on_complete=lambda *_: self.effects.remove_widget(milo))
        anim.start(milo)
        milo.react("celebrate")

    def narrate(self, text, key=None):
        a = app()
        if a and getattr(a, "audio", None):
            a.audio.narrate(text, key=key)

    # ------------------------------------------------------------------ #
    # Shared stage layout: guide on the left, activity on the right.
    # ------------------------------------------------------------------ #
    def stage_frame(self, guide, accent, prompt="", on_replay=None):
        char = app().content.character(guide) if app() else {"id": guide}
        self.mascot = Mascot(char=char, cloud=True, size_hint=(0.17, 0.36),
                             pos_hint={"center_x": 0.11, "y": 0.2})
        self.content.add_widget(self.mascot)
        if on_replay:
            def poke(w, touch):
                if w.collide_point(*touch.pos):
                    on_replay()
                    return True
                return False
            self.mascot.bind(on_touch_down=poke)

        self.stage = BoxLayout(orientation="vertical", size_hint=(0.76, None),
                               pos_hint={"right": 0.98, "y": 0}, spacing=dp(12),
                               padding=[0, dp(8), 0, dp(18)])
        self.bind(height=lambda *_: setattr(self.stage, "height", self.height - dp(100)))
        self.stage.height = self.height - dp(100)
        self.content.add_widget(self.stage)

        head = BoxLayout(size_hint_y=None, height=dp(88), spacing=dp(12))
        self.prompt = Bubble(prompt, font_size=dp(32))
        self.prompt_lbl = self.prompt.label
        head.add_widget(self.prompt)
        if on_replay:
            self.replay = IconButton(icon="speaker", on_tap=lambda *_: on_replay(),
                                     size_hint=(None, None), size=(dp(88), dp(88)),
                                     bg_color=list(config.PALETTE["sun"]),
                                     icon_color=list(config.PALETTE["ink"]))
            head.add_widget(self.replay)
        self.stage.add_widget(head)
        self.stage_head = head

        self.progress = ChunkyProgressBar(size_hint_y=None, height=dp(24))
        self.progress.bar_color = list(accent)
        return self.stage

    def finish_stage(self):
        self.stage.add_widget(self.progress)

    def choice_grid(self, **kw):
        kw.setdefault("spacing", dp(20))
        kw.setdefault("padding", [0, dp(6), 0, dp(10)])
        return GridLayout(rows=1, **kw)

    def feedback(self, outcome, tile, stage):
        """Shared celebration for a correct answer."""
        a = app()
        tile.flash(config.PALETTE["mint"])
        a.audio.play_sfx("correct")
        self.star_counter.bump(outcome.result.stars_awarded)
        self.progress.value = a.session.stage_summary(stage).ratio
        if outcome.celebrate or outcome.new_rewards:
            self.celebrate(big=outcome.celebrate)
            self.mascot.react("celebrate")
            self.show_reward(outcome)
        else:
            particles.star_pop(self.effects, tile.center)
            self.mascot.react()

    def show_reward(self, outcome):
        from ..ui.assets import character_image, content_icon, ui_image
        from ..core.rewards import BADGES, STICKERS
        a = app()
        unlocked = outcome.result.stage_unlocked
        if unlocked:
            st = config.STAGE_BY_ID[unlocked]
            art, text, sfx = sky.land_art(st["key"]), f"{st['title']} is open!", "levelup"
        elif outcome.new_rewards:
            r = outcome.new_rewards[0]
            if r.kind == "sticker":
                art, sfx = content_icon(STICKERS[r.reward_id]["icon"]), "sticker"
                text = f"New sticker: {r.name}!"
            elif r.kind == "badge":
                art, sfx = ui_image(BADGES[r.reward_id]["icon"]), "badge"
                text = f"New badge: {r.name}!"
            else:
                art, sfx = character_image(r.reward_id), "badge"
                text = f"{r.name} joined you!"
        else:
            return
        a.audio.play_sfx(sfx)
        card = RoundedCard(orientation="horizontal", size_hint=(None, None),
                           size=(dp(560), dp(120)), padding=dp(14), spacing=dp(12),
                           pos_hint={"center_x": 0.5, "top": 0.98},
                           bg_color=list(config.PALETTE["sun"]))
        card.add_widget(KivyImage(source=art or "", fit_mode="contain", mipmap=True,
                                  size_hint_x=None, width=dp(100)))
        card.add_widget(text_label(text, dp(30)))
        self.effects.add_widget(card)
        anim = Animation(opacity=1, d=1.6) + Animation(opacity=0, d=0.4)
        anim.bind(on_complete=lambda *_: self.effects.remove_widget(card))
        anim.start(card)
