"""Stage 3 - Sound Forest (phonics).

Benny Bear practices three jobs that early readers need:
blend the sounds in a word, build the word from its letters, and match a
beginning sound to a picture. A correct round still ends by finding the picture.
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
        self._round = -1
        self._mode = "blend"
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
        self._round += 1
        self._mode = ("blend", "build", "sound")[self._round % 3]
        session = app().session
        self._target = session.next_item(self.STAGE,
                                          exclude=self._target.id if self._target else None)
        if not self._target:
            return
        if self._mode == "build":
            self._start_build()
        elif self._mode == "sound":
            self._start_beginning_sound()
        else:
            self._start_blend()

    def _replay(self):
        if not self._target or self._locked:
            return
        if self._mode == "sound":
            first = self._target.data.get("phonemes", [self._target.label[0]])[0]
            self.mascot.say(first, key=f"sound_{first}")
        else:
            self.mascot.say(self._target.label, key=self._target.id)

    def _start_blend(self):
        self._build_phonemes()
        self._build_picture_choices()
        team = next((ph for ph in self._target.data.get("phonemes", []) if len(ph) > 1), "")
        if team:
            self.prompt_lbl.text = f"{team} is one sound. Tap each sound, then find the picture!"
            self.later(lambda: self.mascot.say(team, key=f"sound_{team}"), 0.35)
        else:
            self.prompt_lbl.text = "Tap each sound, then find the picture!"
        self.later(self._phoneme_tiles[0].wiggle, 0.6)
        if app().session.needs_support(self.STAGE, self._target) and not team:
            first = self._target.data.get("phonemes", [self._target.label[0]])[0]
            self.later(lambda: self.mascot.say(first, key=f"sound_{first}"), 0.4)

    def _start_build(self):
        self.prompt_lbl.text = "Listen, then build the word."
        self.mascot.say(self._target.label, key=self._target.id)
        self._build_letter_tiles()
        self._build_picture_choices(reveal=True)
        for tile in self.choice_row.children:
            tile.opacity = 1
            tile.disabled = True

    def _start_beginning_sound(self):
        first = self._target.data.get("phonemes", [self._target.label[0]])[0]
        self.prompt_lbl.text = "Which picture starts with this sound?"
        self.phoneme_row.clear_widgets()
        self.phoneme_row.cols = 1
        cue = GlyphTile(glyph=first, emoji="", on_tap=lambda *_: self._replay())
        cue.bg_color = list(config.PALETTE["sun"])
        cue.glyph_color = list(theme.readable(self.ACCENT))
        self.phoneme_row.add_widget(cue)
        self._build_picture_choices(reveal=True, distinct_sound=True)
        self.later(lambda: self.mascot.say(first, key=f"sound_{first}"), 0.35)

    def _build_letter_tiles(self):
        Animation.cancel_all(self.phoneme_row)
        self.phoneme_row.spacing = [dp(18), dp(18)]
        self.phoneme_row.clear_widgets()
        letters = list(self._target.data.get("graphemes") or self._target.label)
        alphabet = "abcdefghijklmnopqrstuvwxyz"
        extras = [ch for ch in alphabet if ch not in letters]
        session = app().session
        session.rng.shuffle(extras)
        tiles = letters + extras[:2]
        session.rng.shuffle(tiles)
        self.phoneme_row.cols = len(tiles)
        self._phoneme_tiles = []
        self._built = []
        for ch in tiles:
            tile = GlyphTile(glyph=ch, emoji="", on_tap=self._make_letter_handler(ch))
            tile.bg_color = list(config.PALETTE["cream"])
            tile.glyph_color = list(theme.readable(self.ACCENT))
            self.phoneme_row.add_widget(tile)
            self._phoneme_tiles.append(tile)

    def _make_letter_handler(self, letter):
        def handler(tile):
            if self._locked or self._mode != "build":
                return
            graphemes = list(self._target.data.get("graphemes") or self._target.label)
            need = graphemes[self._tapped]
            phonemes = list(self._target.data.get("phonemes") or [])
            if app().audio.voice_path(f"sound_{letter}"):
                key = f"sound_{letter}"
            elif len(graphemes) == len(phonemes) and self._tapped < len(phonemes) and letter == need:
                key = f"sound_{phonemes[self._tapped]}"
            elif len(letter) > 1:
                key = f"sound_{letter}"
            else:
                key = f"letter_{letter}"
            self.mascot.say(letter, key=key)
            if letter == need and tile not in self._built:
                self._built.append(tile)
                tile.flash(config.PALETTE["sun"])
                self._tapped += 1
                if self._tapped >= len(graphemes):
                    self._locked = True
                    self.later(self._finish_build, 0.45)
            else:
                tile.flash(config.PALETTE["coral"])
                app().audio.play_sfx("wrong")
        return handler

    def _finish_build(self):
        self.prompt_lbl.text = f"{self._target.label}! You built the word."
        self.mascot.say(self._target.label, key=self._target.id, kind="happy")
        outcome = app().session.answer(self.STAGE, self._target, True)
        self.feedback(outcome, self._built[-1], self.STAGE)
        self.later(self._next_round, 2.2 if outcome.celebrate else 1.7)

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
            if self._locked or self._mode != "blend":
                return
            self.mascot.say(sound, key=f"sound_{phoneme}")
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
        rhymes = self._target.data.get("rhymes", [])
        self.prompt_lbl.text = f"{self._target.label}! Now find the picture."
        if rhymes:
            self.prompt_lbl.text = f"{self._target.label}! Like {', '.join(rhymes[:2])}. Find the picture."
        self.mascot.say(self._target.label, key=self._target.id, kind="happy")
        Animation(spacing=[0, 0], d=0.35, t="out_back").start(self.phoneme_row)
        for tile in self.choice_row.children:
            Animation(opacity=1, d=0.3).start(tile)

    def _build_picture_choices(self, reveal=False, distinct_sound=False):
        from ..ui.assets import content_icon
        session = app().session
        if distinct_sound:
            choices = self._sound_choices()
        else:
            choices = session.build_choices(self.STAGE, self._target)
        self.choice_row.cols = len(choices)
        self.choice_row.clear_widgets()
        for item in choices:
            tile = GlyphTile(glyph="", emoji="",
                             image=content_icon(item.id, item.emoji) or "",
                             on_tap=self._make_choice_handler(item))
            tile.item = item
            tile.bg_color = list(config.PALETTE["cream"])
            tile.opacity = 1 if reveal else 0.8
            self.choice_row.add_widget(tile)

    def _sound_choices(self):
        session = app().session
        target_sound = self._target.data.get("phonemes", [self._target.label[0]])[0]
        pool = [it for it in session.content.items(self.STAGE)
                if it.id != self._target.id
                and it.data.get("phonemes", [it.label[0]])[0] != target_sound]
        n = max(1, session.adaptive.num_choices(session.pid, self.STAGE) - 1)
        distractors = session.adaptive.distractors(self._target, pool, min(n, len(pool)))
        choices = [self._target, *distractors]
        session.rng.shuffle(choices)
        return choices

    def _make_choice_handler(self, item):
        def handler(tile):
            self._on_choice(item, tile)
        return handler

    def _on_choice(self, item: ContentItem, tile: GlyphTile):
        if self._locked or self._mode == "build":
            return
        if self._mode == "blend" and self._tapped < len(getattr(self, "_phoneme_tiles", [])):
            return
        correct = item.id == self._target.id
        if correct:
            self._locked = True
            self.cancel_later()
            outcome = app().session.answer(self.STAGE, self._target, True)
            line = "You found the sound!" if self._mode == "sound" else f"You blended {self._target.label}!"
            self.mascot.say(line, key="ln_you_did_it")
            self.feedback(outcome, tile, self.STAGE)
            self.later(self._next_round, 2.2 if outcome.celebrate else 1.7)
        else:
            tile.flash(config.PALETTE["coral"])
            app().audio.play_sfx("wrong")
            app().session.answer(self.STAGE, self._target, False)
            self.mascot.say(NAV_LINES["retry_sound"], key="retry_sound", kind="encourage")
