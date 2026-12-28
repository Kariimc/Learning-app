"""Rewards Room - sticker book, badge shelf, daily treasure chest.

Hosted by Milo Monkey. Owned rewards are bright; not-yet-earned ones are faded
silhouettes to invite collection. Nothing here is ever lost.
"""
from __future__ import annotations

from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.scrollview import ScrollView

from .. import config
from ..ui import particles, sky
from ..ui.assets import character_image, content_icon, ui_image
from ..ui.widgets import BigButton, Mascot, text_label
from .base import BaseScreen, app


class RewardsRoomScreen(BaseScreen):
    title = "My Treasures"

    def build(self):
        char = app().content.character("milo_monkey") if app() else {"id": "milo_monkey"}
        self.mascot = Mascot(char=char, cloud=True, size_hint=(0.18, 0.3),
                             pos_hint={"center_x": 0.115, "y": 0.45})
        self.content.add_widget(self.mascot)

        self.chest_btn = BigButton(text="Open Daily Chest", size=(dp(230), dp(84)),
                                   size_hint=(None, None), font_size=dp(26),
                                   pos_hint={"center_x": 0.11, "y": 0.2},
                                   bg_color=list(config.PALETTE["coral"]),
                                   on_tap=lambda *_: self._claim_chest())
        self.content.add_widget(self.chest_btn)

        self.scroll = ScrollView(size_hint=(0.76, None), pos_hint={"right": 0.98, "y": 0},
                                 do_scroll_x=False)
        self.bind(height=lambda *_: setattr(self.scroll, "height", self.height - dp(104)))
        self.scroll.height = self.height - dp(104)
        self.column = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(8),
                                padding=[0, 0, 0, dp(24)])
        self.column.bind(minimum_height=self.column.setter("height"))
        self.scroll.add_widget(self.column)
        self.content.add_widget(self.scroll)

    def refresh(self):
        if not app().session.profile:
            app().go("profiles")
            return
        self.mascot.idle()
        self._render()
        self.later(lambda: self.mascot.say("Wonderful!", key="ln_wonderful", kind="happy"), 0.3)

    def _grid(self, entries, keep_label=False):
        grid = GridLayout(cols=4, spacing=dp(6), size_hint_y=None)
        grid.bind(minimum_height=grid.setter("height"))
        for i, (art, label, caption, owned) in enumerate(entries):
            grid.add_widget(sky.Standing(
                art=art or None, label=label if owned or keep_label else "?",
                caption=caption, which=(i % 2) + 1, dim=not owned,
                size_hint=(1, None), height=dp(230 if caption else 180),
                label_size=dp(22),
                on_tap=(lambda w, l=label: self._cheer(l)) if owned else None))
        self.column.add_widget(grid)

    def _cheer(self, label):
        app().audio.play_sfx("sticker")
        self.mascot.say("Great job!", key="ln_great_job", kind="happy")

    def _render(self):
        """Every treasure stands on its own cloud."""
        self.column.clear_widgets()
        session = app().session
        goal = session.daily_goal()
        if goal["chest_claimed"]:
            self.chest_btn.text = "Chest opened today"
        elif goal["complete"]:
            self.chest_btn.text = "Open Daily Chest"
        else:
            self.chest_btn.text = f"Daily goal {goal['done']}/{goal['goal']}"

        stickers = session.rewards.sticker_book(session.pid)
        self.column.add_widget(self._section_label(
            f"My Stickers  {sum(s['owned'] for s in stickers)}/{len(stickers)}"))
        self._grid([(content_icon(s["icon"]), s["name"], "", s["owned"]) for s in stickers])

        badges = session.rewards.badge_shelf(session.pid)
        self.column.add_widget(self._section_label(
            f"My Badges  {sum(b['owned'] for b in badges)}/{len(badges)}"))
        self._grid([(ui_image(b["icon"]), b["name"], b["desc"], b["owned"]) for b in badges],
                   keep_label=True)

        friends = ["reading_rabbit"] + session.rewards.owned(session.pid, "character")
        cast = list(app().content.characters)
        self.column.add_widget(self._section_label("My Friends"))
        self._grid([(character_image(c), app().content.character(c)["name"], "", c in friends)
                    for c in cast])

    def _section_label(self, text):
        return text_label(text, dp(36), size_hint_y=None, height=dp(54))

    def _claim_chest(self):
        session = app().session
        grant = session.rewards.claim_daily_chest(session.pid)
        if grant:
            app().audio.play_sfx("chest")
            self.mascot.say("You did it!", key="ln_you_did_it", kind="celebrate")
            particles.celebrate(self.effects, big=True)
            self.star_counter.count = session.stars()
            self._render()
        else:
            self.mascot.react("encourage")
