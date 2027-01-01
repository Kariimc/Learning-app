"""Shared 'find / match' activity used by Stages 1, 2 and 4.

Flow: a mascot poses a prompt ("Find the letter A!"), the child taps among a row
of big tiles. Correct -> celebrate + advance. Wrong -> gentle nudge, narrate
again, let them keep trying (never punished, never blocked).

Subclasses customise only:
  * ``STAGE`` / ``GUIDE`` / ``ACCENT``
  * ``prompt_text(item)``        - what the mascot asks
  * ``tile_glyph(item)``         - big glyph on each tile
  * ``tile_emoji(item)``         - small emoji on each tile
"""
from __future__ import annotations

from typing import List, Optional

from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.image import Image as KivyImage
from kivy.uix.widget import Widget

from .. import config
from ..core.content import ContentItem
from ..core.voice_lines import NAV_LINES
from ..ui import theme
from ..ui.widgets import GlyphTile, RoundedCard
from .base import BaseScreen, app


class MatchingStageScreen(BaseScreen):
    STAGE = 1
    GUIDE = "reading_rabbit"
    ACCENT = config.PALETTE["mint"]
    PICTURE_TILES = False   # subclasses whose tiles are pictures opt in

    def __init__(self, **kwargs):
        self._target: Optional[ContentItem] = None
        self._choices: List[ContentItem] = []
        self._locked = False
        super().__init__(**kwargs)

    # ------------------------------------------------------------------ #
    @property
    def title(self):
        return config.STAGE_BY_ID[self.STAGE]["title"]

    def build(self):
        stage = self.stage_frame(self.GUIDE, self.ACCENT, on_replay=self._speak_target)
        # Optional picture cue for the target (a word's picture, a letter's word).
        self.cue_box = BoxLayout(size_hint_y=0.5)
        self.cue = RoundedCard(size_hint_x=0.36, padding=dp(12))
        self.cue_img = KivyImage(fit_mode="contain", mipmap=True)
        self.cue.add_widget(self.cue_img)
        self.cue_box.add_widget(Widget())
        self.cue_box.add_widget(self.cue)
        self.cue_box.add_widget(Widget())
        self.choice_row = self.choice_grid()
        stage.add_widget(self.choice_row)
        self.finish_stage()

    # ------------------------------------------------------------------ #
    def refresh(self):
        if not app() or not app().session.profile:
            return
        self.mascot.idle()
        self._update_progress()
        self._next_round()

    def _update_progress(self):
        summ = app().session.stage_summary(self.STAGE)
        self.progress.value = summ.ratio

    # ------------------------------------------------------------------ #
    def _next_round(self):
        self._locked = False
        session = app().session
        self._target = session.next_item(self.STAGE, exclude=self._target.id if self._target else None)
        if self._target is None:
            return
        self._choices = session.build_choices(self.STAGE, self._target)
        self._render_choices()
        self.prompt_lbl.text = self.prompt_text(self._target)
        cue = self.cue_image(self._target)
        if self.cue_box.parent:
            self.stage.remove_widget(self.cue_box)
        if cue:
            self.cue_img.source = cue
            self.stage.add_widget(self.cue_box, index=2)
        self.later(self._speak_target, 0.3)

    def _render_choices(self):
        self.choice_row.cols = len(self._choices)
        self.choice_row.rows = 1
        self.choice_row.clear_widgets()
        for item in self._choices:
            glyph = self.tile_glyph(item)
            img = ""
            if self.PICTURE_TILES:
                from ..ui.assets import content_icon
                img = content_icon(item.id, item.emoji) or ""
            tile = GlyphTile(
                glyph=glyph, emoji=self.tile_emoji(item), image=img,
                on_tap=self._make_handler(item),
            )
            tile.item = item
            tile.bg_color = list(config.PALETTE["cream"])
            if item.color:
                tile.glyph_color = list(theme.readable(config.hex_rgba(item.color)))
            self.choice_row.add_widget(tile)

    def _make_handler(self, item):
        def handler(tile):
            self._on_choice(item, tile)
        return handler

    def narration_key(self, item: ContentItem) -> str:
        """Override per stage to route to the right voice file."""
        return item.id

    def _speak_target(self):
        if self._target and not self._locked:
            self.prompt_lbl.text = self.prompt_text(self._target)
            self.mascot.say(self.prompt_text(self._target),
                            key=self.narration_key(self._target))

    # ------------------------------------------------------------------ #
    def _on_choice(self, item: ContentItem, tile: GlyphTile):
        if self._locked:
            return
        correct = item.id == self._target.id
        if correct:
            self._locked = True
            self.cancel_later()
            outcome = app().session.answer(self.STAGE, self._target, True)
            self.mascot.say(outcome.encouragement, key=outcome.encouragement_key)
            self.prompt_lbl.text = outcome.encouragement
            self.feedback(outcome, tile, self.STAGE)
            self.later(self._next_round, 2.2 if outcome.celebrate else 1.6)
        else:
            tile.flash(config.PALETTE["coral"])
            app().audio.play_sfx("wrong")
            app().session.answer(self.STAGE, self._target, False)
            self.prompt_lbl.text = NAV_LINES["retry_listen"]
            self.mascot.say(NAV_LINES["retry_listen"], key="retry_listen", kind="encourage")
            self.cancel_later()
            self.later(self._speak_target, 2.6)
            if app().session.needs_support(self.STAGE, self._target):
                for t in self.choice_row.children:
                    if t.item.id == self._target.id:
                        self.later(t.wiggle, 3.2)

    # ------------------------------------------------------------------ #
    # Overridable presentation
    # ------------------------------------------------------------------ #
    def prompt_text(self, item: ContentItem) -> str:
        return f"Find {item.label}!"

    def tile_glyph(self, item: ContentItem) -> str:
        return item.label

    def tile_emoji(self, item: ContentItem) -> str:
        return item.emoji

    def cue_image(self, item: ContentItem) -> Optional[str]:
        return None
