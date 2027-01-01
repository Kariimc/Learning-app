"""Profile select - 'Who's reading today?'.

Each child stands on their own cloud, the same way the six lands do on the map.
Tapping a cloud picks that child; the last cloud makes a new one. A small corner
button opens the parent area behind a gate.

The flat colour tiles this replaced were the method Kariim rejected: a picture
laid on a rectangle of paint, with the name clipped in half underneath it.
"""
from __future__ import annotations

from kivy.clock import Clock
from kivy.metrics import dp
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.modalview import ModalView

from .. import config
from ..ui import sky, theme
from ..ui.widgets import BigButton, GlyphTile, RoundedCard, text_label
from .base import BaseScreen, app

AVATARS = ["reading_rabbit", "benny_bear", "penny_penguin", "ollie_owl", "milo_monkey"]


def cloud_spots(n: int):
    """Where n clouds float: a gentle wave across the sky, two rows when the
    family grows. Never a strict grid; the sky is a place, not a table."""
    if n <= 1:
        return [(0.50, 0.5)]
    rows = 1 if n <= 4 else 2
    per = (n + rows - 1) // rows
    spots = []
    for i in range(n):
        r, c = divmod(i, per)
        count = min(per, n - r * per)
        x = (c + 1) / (count + 1)
        if rows == 1:
            y = 0.52 if i % 2 == 0 else 0.44
        else:
            y = 0.64 if r == 0 else 0.27
            x += 0.03 if r else -0.03
        spots.append((x, y))
    return spots


class ProfileSelectScreen(BaseScreen):
    show_topbar = False

    def build(self):
        self.heading = Label(text="Who's reading today?", font_size=dp(48), bold=True,
                             font_name=theme.font(), color=config.PALETTE["ink"],
                             outline_color=(1, 0.97, 0.9, 1), outline_width=max(1, int(dp(3))),
                             pos_hint={"center_x": 0.5, "top": 0.97}, size_hint=(1, None),
                             height=dp(80))
        self.content.add_widget(self.heading)

        self.clouds = []
        self._cloud_float_ev = None

        self.parent_btn = BigButton(text="Parents", size=(dp(170), dp(64)),
                                    size_hint=(None, None), font_size=dp(26),
                                    pos_hint={"right": 0.98, "y": 0.03},
                                    bg_color=list(config.PALETTE["cream"]),
                                    color=config.PALETTE["grape"],
                                    on_tap=lambda *_: self._open_parent_gate())
        self.content.add_widget(self.parent_btn)

    def refresh(self):
        for c in self.clouds:
            self.content.remove_widget(c)
        self.clouds = []
        from ..ui.assets import character_image
        profiles = app().session.profiles.list()
        spots = cloud_spots(len(profiles) + 1)
        for n, prof in enumerate(profiles):
            cx, cy = spots[n]
            cloud = sky.Perched(art=character_image(prof.avatar) or None,
                                cxf=cx, cyf=cy, label=prof.name,
                                phase=n * 1.37, which=(n % 2) + 1,
                                on_tap=self._make_select(prof.id))
            self.content.add_widget(cloud)
            self.clouds.append(cloud)
        cx, cy = spots[len(profiles)]
        add = sky.Perched(art=None, cxf=cx, cyf=cy - 0.06, label="+ New",
                          phase=len(profiles) * 1.37, which=(len(profiles) % 2) + 1,
                          label_size=dp(36), label_color=config.PALETTE["grape"],
                          on_tap=lambda *_: self._add_profile())
        self.content.add_widget(add)
        self.clouds.append(add)
        self._t = 0.0
        self._float(0)
        if self._cloud_float_ev is None:
            self._cloud_float_ev = Clock.schedule_interval(self._float, 1 / 30.0)

    def on_pre_leave(self, *args):
        if self._cloud_float_ev is not None:
            self._cloud_float_ev.cancel()
            self._cloud_float_ev = None
        super().on_pre_leave(*args)

    def _float(self, dt):
        from ..ui.particles import calm
        self._t = getattr(self, "_t", 0.0) + (0 if calm() else dt)
        n = len(self.clouds)
        per = n if n <= 4 else (n + 1) // 2
        size = min(self.width / (per + 1) * 0.62, self.height * (0.3 if n <= 4 else 0.18))
        for c in self.clouds:
            c.wpx = size
            c.step(self._t, self.width, self.height)

    def _make_select(self, pid):
        def handler(tile):
            app().select_profile(pid)
        return handler

    # ------------------------------------------------------------------ #
    def _add_profile(self):
        modal = ModalView(size_hint=(0.92, 0.7), auto_dismiss=True, background_color=(0, 0, 0, 0))
        card = RoundedCard(orientation="vertical", padding=dp(20), spacing=dp(12))
        card.add_widget(text_label("Pick your buddy!", dp(44), size_hint=(1, 0.2)))
        row = GridLayout(cols=5, spacing=dp(12), size_hint=(1, 0.8))
        from ..ui.assets import character_image
        for avatar in AVATARS:
            char = app().content.character(avatar)
            portrait = character_image(avatar) or ""
            name = char.get("name", avatar)
            tile = GlyphTile(glyph=name, emoji="" if portrait else name,
                             image=portrait, on_tap=self._make_create(avatar, modal))
            tile.bg_color = list(config.hex_rgba(char.get("color", "#FFF6E9")))
            tile.glyph = name.split()[-1]
            tile.fixed_font = dp(30)
            tile._scale()
            row.add_widget(tile)
        card.add_widget(row)
        modal.add_widget(card)
        modal.open()

    def _make_create(self, avatar, modal):
        def handler(tile):
            n = len(app().session.profiles.list()) + 1
            prof = app().session.profiles.create(name=f"Reader {n}", avatar=avatar)
            modal.dismiss()
            app().select_profile(prof.id)
        return handler

    # ------------------------------------------------------------------ #
    def _open_parent_gate(self):
        """Simple multiply-gate keeps young children out of the parent area."""
        from .parent_dashboard import ParentGate
        ParentGate(on_success=self._open_parent).open()

    def _open_parent(self):
        session = app().session
        if not session.profile:
            profiles = session.profiles.list()
            if not profiles:
                self._add_profile()
                return
            session.set_profile(profiles[0].id)
        app().go("parent")
