"""Stage 3 - Sound Forest (phonics: blending).

Benny Bear shows a CVC word split into phoneme tiles (c | a | t). The child taps
each tile left-to-right to hear its sound, the tiles slide together to "build"
the word, then the child picks the matching picture to prove the blend.
"""
from __future__ import annotations

from typing import Optional

from kivy.animation import Animation
from kivy.metrics import dp

from .. import config
from ..core.content import ContentItem
from ..core.voice_lines import NAV_LINES
from ..ui import theme
from ..ui.widgets import GlyphTile
from .base import BaseScreen, app


class Stage3Screen(BaseScreen):
    STAGE = 3
    GUIDE = "benny_bear"
    ACCENT = config.PALETTE["grape"]
    title = "Sound Forest"
    bg_image_key = "phonics"

    def __init__(self, **kwargs):
        self._target: Optional[ContentItem] = None
        self._tapped = 0
        self._locked = False
        super().__init__(**kwargs)

    def build(self):
        stage = self.stage_frame(self.GUIDE, self.ACCENT, "Let's sound it out!",
                                 on_replay=self._replay)
        self.phoneme_row = self.choice_grid(size_hint_y=0.8, spacing=dp(40),
                                            padding=[dp(80), dp(6), dp(80), dp(10)])
        stage.add_widget(self.phoneme_row)
        self.choice_row = self.choice_grid(size_hint_y=1.1)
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
        self.progress.value = app().session.stage_summary(self.STAGE).ratio

    def _next_round(self):
        self._locked = False
        self._tapped = 0
        session = app().session
        self._target = session.next_item(self.STAGE,
                                          exclude=self._target.id if self._target else None)
        if not self._target:
            return
        self._build_phonemes()
        self._build_choices()
        self.prompt_lbl.text = "Tap each sound, then find the picture!"
        self.later(self._phoneme_tiles[0].wiggle, 0.6)
        if session.needs_support(self.STAGE, self._target):
            first = self._target.data.get("phonemes", [self._target.label[0]])[0]
            self.later(lambda: self.mascot.say(first, key=f"sound_{first[0]}"), 0.4)

    def _replay(self):
        if self._target and not self._locked:
            self.mascot.say(self._target.label, key=self._target.id)

    def _build_phonemes(self):
        Animation.cancel_all(self.phoneme_row)
        self.phoneme_row.spacing = [dp(40), dp(40)]
        self.phoneme_row.clear_widgets()
        phonemes = self._target.data.get("phonemes", list(self._target.label))
        sounds = self._target.data.get("sounds", phonemes)
        self.phoneme_row.cols = len(phonemes)
        self._phoneme_tiles = []
        for i, ph in enumerate(phonemes):
            tile = GlyphTile(glyph=ph, emoji="",
                             on_tap=self._make_phoneme_handler(i, ph, sounds[i] if i < len(sounds) else ph))
            tile.bg_color = list(config.PALETTE["cream"])
            tile.glyph_color = list(theme.readable(self.ACCENT))
            self.phoneme_row.add_widget(tile)
            self._phoneme_tiles.append(tile)

    def _make_phoneme_handler(self, index, phoneme, sound):
        def handler(tile):
            if self._locked:
                return
            self.mascot.say(sound, key=f"sound_{phoneme[0]}")
            tile._rest = list(config.PALETTE["sun"])
            tile.flash(config.PALETTE["sun"])
            if index == self._tapped:
                self._tapped += 1
                if self._tapped >= len(self._phoneme_tiles):
                    self.later(self._blend, 0.7)
                else:
                    self._phoneme_tiles[self._tapped].wiggle()
            elif index > self._tapped:
                self._phoneme_tiles[self._tapped].wiggle()
        return handler

    def _blend(self):
        # Slide tiles together and announce the whole word.
        rhymes = self._target.data.get("rhymes", [])
        self.prompt_lbl.text = f"{self._target.label}! Now find the picture."
        if rhymes:
            self.prompt_lbl.text = f"{self._target.label}! Like {', '.join(rhymes[:2])}. Find the picture."
        self.mascot.say(self._target.label, key=self._target.id, kind="happy")
        Animation(spacing=[0, 0], d=0.35, t="out_back").start(self.phoneme_row)
        for tile in self.choice_row.children:
            Animation(opacity=1, d=0.3).start(tile)

    def _build_choices(self):
        from ..ui.assets import content_icon
        session = app().session
        choices = session.build_choices(self.STAGE, self._target)
        self.choice_row.cols = len(choices)
        self.choice_row.clear_widgets()
        for item in choices:
            tile = GlyphTile(glyph="", emoji="",
                             image=content_icon(item.id, item.emoji) or "",
                             on_tap=self._make_choice_handler(item))
            tile.item = item
            tile.bg_color = list(config.PALETTE["cream"])
            tile.opacity = 0.8
            self.choice_row.add_widget(tile)

    def _make_choice_handler(self, item):
        def handler(tile):
            self._on_choice(item, tile)
        return handler

    def _on_choice(self, item: ContentItem, tile: GlyphTile):
        if self._locked:
            return
        correct = item.id == self._target.id
        if correct:
            self._locked = True
            self.cancel_later()
            outcome = app().session.answer(self.STAGE, self._target, True)
            self.mascot.say(f"You blended {self._target.label}!", key="ln_you_did_it")
            self.feedback(outcome, tile, self.STAGE)
            self.later(self._next_round, 2.2 if outcome.celebrate else 1.7)
        else:
            tile.flash(config.PALETTE["coral"])
            app().audio.play_sfx("wrong")
            app().session.answer(self.STAGE, self._target, False)
            self.mascot.say(NAV_LINES["retry_sound"], key="retry_sound", kind="encourage")
