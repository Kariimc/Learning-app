"""Stage 5 - Sentence River (sentence reading).

Penny Penguin shows a full sentence as word tiles. Tapping "Read" highlights each
word in turn while it is spoken (word-by-word karaoke). The child then taps the
picture that matches the sentence to advance.
"""
from __future__ import annotations

from typing import Optional

from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.widget import Widget

from .. import config
from ..core.content import ContentItem
from ..core.voice_lines import NAV_LINES
from ..ui.widgets import BigButton, GlyphTile, WordLine
from .base import BaseScreen, app


class Stage5Screen(BaseScreen):
    STAGE = 5
    GUIDE = "penny_penguin"
    ACCENT = config.PALETTE["sky_deep"]
    title = "Sentence River"
    bg_image_key = "sentences"

    def __init__(self, **kwargs):
        self._target: Optional[ContentItem] = None
        self._locked = False
        super().__init__(**kwargs)

    def build(self):
        stage = self.stage_frame(self.GUIDE, self.ACCENT, "Read, then find the picture!")
        self.sentence = WordLine(size_hint_y=0.55)
        stage.add_widget(self.sentence)
        row = BoxLayout(size_hint_y=None, height=dp(88))
        self.read_btn = BigButton(text="Read it!", size=(dp(260), dp(88)),
                                  size_hint=(None, None),
                                  bg_color=list(config.PALETTE["sun"]),
                                  on_tap=lambda *_: self._read_along())
        row.add_widget(Widget())
        row.add_widget(self.read_btn)
        row.add_widget(Widget())
        stage.add_widget(row)
        self.choice_row = self.choice_grid(size_hint_y=1)
        stage.add_widget(self.choice_row)
        self.finish_stage()

    # ------------------------------------------------------------------ #
    def refresh(self):
        if not app() or not app().session.profile:
            return
        self.mascot.idle()
        self.progress.value = app().session.stage_summary(self.STAGE).ratio
        self._next_round()

    def on_pre_leave(self, *args):
        self.sentence.stop()
        super().on_pre_leave(*args)

    def _next_round(self):
        self._locked = False
        session = app().session
        self._target = session.next_item(self.STAGE,
                                          exclude=self._target.id if self._target else None)
        if not self._target:
            return
        self.sentence.set_words(self._target.data.get("words", self._target.label.split()))
        self._render_choices()
        if session.needs_support(self.STAGE, self._target):
            self.prompt_lbl.text = "Read, then find the picture!"
            self.later(self._read_along, 0.4)
        else:
            # Support fades as reading grows: the child reads first.
            self.prompt_lbl.text = "Your turn to read! Then find the picture."

    def _read_along(self):
        """Karaoke highlight: speak each word and tint it as it's spoken."""
        if self._target and not self._locked:
            self.mascot.react("talk")
            self.sentence.read()

    def _render_choices(self):
        from ..ui.assets import content_icon
        choices = app().session.build_choices(self.STAGE, self._target)
        self.choice_row.cols = len(choices)
        self.choice_row.clear_widgets()
        for item in choices:
            icon = content_icon(item.data.get("icon") or item.id, item.emoji) or ""
            tile = GlyphTile(glyph="", emoji="", image=icon,
                             on_tap=self._make_handler(item))
            tile.item = item
            tile.bg_color = list(config.PALETTE["cream"])
            self.choice_row.add_widget(tile)

    def _make_handler(self, item):
        def handler(tile):
            self._on_choice(item, tile)
        return handler

    def _on_choice(self, item: ContentItem, tile: GlyphTile):
        if self._locked:
            return
        self.sentence.stop()
        self.cancel_later()
        if item.id == self._target.id:
            self._locked = True
            outcome = app().session.answer(self.STAGE, self._target, True)
            self.mascot.say(f"Yes! {self._target.label}", key="ln_you_found_it")
            self.feedback(outcome, tile, self.STAGE)
            self.later(self._next_round, 2.2 if outcome.celebrate else 1.8)
        else:
            tile.flash(config.PALETTE["coral"])
            app().audio.play_sfx("wrong")
            app().session.answer(self.STAGE, self._target, False)
            self.mascot.say(NAV_LINES["retry_read"], key="retry_read", kind="encourage")
            self.later(self._read_along, 2.6)
