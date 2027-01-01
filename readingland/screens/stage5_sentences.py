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
from ..ui.icons import IconButton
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
        self._listening = False
        super().__init__(**kwargs)

    def build(self):
        stage = self.stage_frame(self.GUIDE, self.ACCENT, "Read, then find the picture!")
        self.sentence = WordLine(size_hint_y=0.55)
        stage.add_widget(self.sentence)
        row = BoxLayout(size_hint_y=None, height=dp(88))
        self.read_btn = BigButton(text="Read it!", size=(dp(220), dp(88)),
                                  size_hint=(None, None),
                                  bg_color=list(config.PALETTE["sun"]),
                                  on_tap=lambda *_: self._read_along())
        self.listen_btn = IconButton(icon="mic", size=(dp(96), dp(88)),
                                     size_hint=(None, None),
                                     bg_color=list(config.PALETTE["mint"]),
                                     on_tap=lambda *_: self._listen())
        row.add_widget(Widget())
        row.add_widget(self.read_btn)
        row.add_widget(self.listen_btn)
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

    def _listen(self):
        """Listen to the child read this sentence and point at missed words."""
        if not self._target or self._locked or self._listening:
            return
        from readingland.core.listen import listener_ready, mic_allowed, request_mic
        if not listener_ready():
            self.prompt_lbl.text = "The listening helper is not ready on this tablet."
            return
        if not mic_allowed():
            self.prompt_lbl.text = "Ask a grown-up to allow the microphone."
            request_mic(lambda: self.later(lambda: self._listen() if mic_allowed() else None, 0))
            return
        self._listening = True
        self.sentence.stop()
        self.prompt_lbl.text = "Read the sentence out loud. Tap a word to hear it."
        prompt = app().audio.voice_path("read")
        if prompt:
            app().audio.narrate("Read.", key="read")
            self.later(self._begin_listen, app().audio.clip_length(prompt, 0.8) + 0.2)
        else:
            self._begin_listen()

    def _begin_listen(self):
        if not self._listening or not self._target:
            return
        self.prompt_lbl.text = "I am listening."
        import threading
        from readingland.core.listen import listen_once

        def work():
            from kivy.clock import Clock

            def partial(text):
                Clock.schedule_once(lambda *_: self._heard_partial(text), 0)

            heard = listen_once(8.0, on_partial=partial, prompt=self._target.label)
            Clock.schedule_once(lambda *_: self._heard(heard), 0)

        threading.Thread(target=work, daemon=True).start()

    def _heard_partial(self, heard):
        if not self._listening or not self._target or not heard:
            return
        from readingland.core.speech import score_reading
        score = score_reading(self._target.label, heard)
        self.sentence.mark_reading(score.matched, score.missed, final=False)
        stuck = [word for word in score.missed if word not in ("a", "the", "i")]
        if stuck and len(score.matched) + len(score.missed) >= 2:
            self.prompt_lbl.text = f"Try this word: {stuck[0]}."

    def _heard(self, heard):
        self._listening = False
        if not self._target or self._locked:
            return
        if not heard:
            self.prompt_lbl.text = "I could not hear a reading. Tap the microphone and try again."
            return
        from readingland.core.speech import score_reading
        score = score_reading(self._target.label, heard)
        self.sentence.mark_reading(score.matched, score.missed)
        app().session.db.log_event(
            app().session.pid, "reading", stage=self.STAGE, item_id=self._target.id,
            correct=score.passed, payload=",".join(score.missed),
        )
        if score.passed and not score.missed:
            self.prompt_lbl.text = "Fantastic reading!"
            self.mascot.say("Fantastic reading!", key="ln_fantastic_reading", kind="happy")
        elif score.passed:
            missed = ", ".join(score.missed[:3])
            self.prompt_lbl.text = f"Almost! Try this little word: {missed}."
            self._coach(score.missed[0])
        else:
            missed = ", ".join(score.missed[:3])
            self.prompt_lbl.text = f"Try these words again: {missed}."
            self._coach(score.missed[0] if score.missed else "")

    def _coach(self, word):
        item = None
        if word:
            for stage in (3, 4):
                for candidate in app().content.items(stage):
                    if candidate.label.lower() == word:
                        item = candidate
                        break
                if item:
                    break
        phonemes = item.data.get("phonemes") if item else None
        if word and app().audio.sound_out(word, phonemes):
            return
        if word and app().audio.word_path(word):
            app().audio.narrate(word)
        else:
            self.mascot.say(NAV_LINES["retry_read"], key="retry_read", kind="encourage")

    def _read_along(self):
        """Karaoke highlight: speak each word and tint it as it's spoken."""
        if self._target and not self._locked:
            self.mascot.react("talk")
            self.sentence.read()

    def _render_choices(self):
        from ..ui.assets import content_icon
        choices = app().session.build_choices(self.STAGE, self._target)
        want_icon = self._target.data.get("icon") or self._target.id
        unique = [self._target]
        seen = {want_icon}
        for item in choices:
            icon_id = item.data.get("icon") or item.id
            if item.id == self._target.id or icon_id in seen:
                continue
            seen.add(icon_id)
            unique.append(item)
        if len(unique) < 2:
            for item in app().content.items(self.STAGE):
                icon_id = item.data.get("icon") or item.id
                if icon_id not in seen:
                    unique.append(item)
                    seen.add(icon_id)
                if len(unique) >= 3:
                    break
        choices = unique[:3]
        app().session.rng.shuffle(choices)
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
