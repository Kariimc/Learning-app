"""Stage 6 - Story Sky (read-along storybooks).

Ollie Owl reads short, interactive books. Each page shows a scene, a line of text
that highlights word-by-word as it's read, and one tappable interactive object.
A library view lists the books; finishing a book marks it mastered.
"""
from __future__ import annotations

from typing import Optional

from kivy.animation import Animation
from kivy.graphics import Color, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.image import Image as KivyImage
from kivy.uix.scrollview import ScrollView
from kivy.uix.widget import Widget

from .. import config
from ..core.content import ContentItem
from ..core.voice_lines import NAV_LINES
from ..ui import particles
from ..ui.assets import card_image, content_icon, ui_image
from ..ui.icons import IconButton
from ..ui.widgets import (GlyphTile, Mascot, RoundedCard, WordLine, text_label)
from .base import BaseScreen, app


class ArtPanel(Widget):
    """Painted art with rounded corners, cropped to fill its box."""

    def __init__(self, source="", **kw):
        super().__init__(**kw)
        with self.canvas:
            Color(1, 1, 1, 1)
            self._r = RoundedRectangle(radius=[dp(22)])
        self._tex = None
        self.bind(pos=self._sync, size=self._sync)
        if source:
            self.set_source(source)

    def set_source(self, source):
        # Mipmapped regions of non-power-of-two art can leave the page half black.
        from kivy.core.image import Image as CoreImage
        self._tex = CoreImage(source, mipmap=False).texture if source else None
        self._sync()

    def _sync(self, *_):
        if not self._tex or self.width <= 0 or self.height <= 0:
            return
        tw, th = self._tex.size
        box = self.width / self.height
        if tw / th > box:
            cw = int(th * box)
            region = self._tex.get_region(int((tw - cw) / 2), 0, cw, int(th))
        else:
            ch = int(tw / box)
            region = self._tex.get_region(0, int((th - ch) / 2), int(tw), ch)
        self._r.texture = region
        self._r.pos = self.pos
        self._r.size = self.size


class _Tap(ButtonBehavior, KivyImage):
    def __init__(self, on_tap, **kw):
        super().__init__(fit_mode="contain", mipmap=True, **kw)
        self._on_tap = on_tap

    def on_release(self):
        self._on_tap(self)


class _Book(ButtonBehavior, RoundedCard):
    def __init__(self, book, on_tap, done, locked=False, missing="", **kw):
        super().__init__(orientation="vertical", padding=dp(14), spacing=dp(8), **kw)
        self._on_tap = on_tap
        self.locked = locked
        self.bg_color = list(config.hex_rgba(book.color) if book.color else config.PALETTE["cream"])
        cover = card_image(f"{book.id}_p0")
        self.add_widget(ArtPanel(cover or "", size_hint_y=0.68))
        if locked:
            title = book.label + (f"\nlearn {missing}" if missing else "\nlearn the sounds")
            self.opacity = 0.55
        else:
            title = book.label + ("  (read!)" if done else "")
        self.add_widget(text_label(title, dp(20) if locked else dp(26), size_hint_y=0.32))

    def on_press(self):
        app().audio.play_sfx("tap")
        Animation(_bounce=0.94, d=0.07).start(self)

    def on_release(self):
        Animation(_bounce=1.0, d=0.15, t="out_back").start(self)
        if self.locked:
            app().audio.play_sfx("locked")
            return
        self._on_tap(self)


class Stage6Screen(BaseScreen):
    STAGE = 6
    GUIDE = "ollie_owl"
    title = "Story Sky"
    bg_image_key = "stories"

    def __init__(self, **kwargs):
        self._book: Optional[ContentItem] = None
        self._page = 0
        self._finished = False
        self._listening = False
        super().__init__(**kwargs)

    def build(self):
        char = app().content.character(self.GUIDE) if app() else {"id": self.GUIDE}
        self.mascot = Mascot(char=char, cloud=True, size_hint=(0.15, 0.3),
                             pos_hint={"center_x": 0.1, "y": 0.1})
        self.content.add_widget(self.mascot)

        # --- Library view --- #
        self.library_scroll = ScrollView(size_hint=(0.78, 0.72),
                                         pos_hint={"right": 0.97, "center_y": 0.44},
                                         do_scroll_x=False, bar_width=dp(8))
        self.library = GridLayout(cols=3, spacing=dp(22), size_hint_y=None,
                                  row_default_height=dp(230), row_force_default=True)
        self.library.bind(minimum_height=self.library.setter("height"))
        self.library_scroll.add_widget(self.library)
        self.content.add_widget(self.library_scroll)

        # --- Reader view (hidden until a book is opened) --- #
        self.reader = BoxLayout(orientation="horizontal", size_hint=(0.96, None),
                                pos_hint={"center_x": 0.5, "y": 0},
                                padding=[0, dp(6), 0, dp(20)], spacing=dp(20))
        self.bind(height=lambda *_: setattr(self.reader, "height", self.height - dp(100)))
        self.reader.height = self.height - dp(100)

        self.scene_card = RoundedCard(size_hint_x=0.55, padding=dp(12))
        scene = FloatLayout()
        self.scene_img = ArtPanel(size_hint=(1, 1), pos_hint={"x": 0, "y": 0})
        scene.add_widget(self.scene_img)
        self.toy = _Tap(self._tap_toy, size_hint=(0.24, 0.24),
                        pos_hint={"right": 0.97, "y": 0.03})
        scene.add_widget(self.toy)
        self.toy_says = RoundedCard(size_hint=(0.8, None), height=dp(64), padding=dp(8),
                                    bg_color=list(config.PALETTE["sun"]),
                                    pos_hint={"center_x": 0.5, "top": 0.97}, opacity=0)
        self.toy_lbl = text_label("", dp(26))
        self.toy_says.add_widget(self.toy_lbl)
        scene.add_widget(self.toy_says)
        self.scene_card.add_widget(scene)
        self.reader.add_widget(self.scene_card)

        side = BoxLayout(orientation="vertical", size_hint_x=0.45, spacing=dp(16))
        self.page_lbl = RoundedCard(size_hint_y=None, height=dp(56), padding=dp(6))
        self.page_text = text_label("", dp(24))
        self.page_lbl.add_widget(self.page_text)
        side.add_widget(self.page_lbl)
        self.text_box = WordLine(highlight=config.PALETTE["grape"], max_font=dp(64))
        side.add_widget(self.text_box)
        self.reader_mascot = Mascot(char=char, cloud=True, size_hint=(0.5, 0.8),
                                    pos_hint={"center_x": 0.5})
        side.add_widget(self.reader_mascot)

        nav = BoxLayout(orientation="horizontal", size_hint_y=None, height=dp(96),
                        spacing=dp(12))
        self.prev_btn = IconButton(icon="prev", size_hint=(1, 1.0),
                                   bg_color=list(config.PALETTE["cream"]),
                                   icon_color=list(config.PALETTE["grape"]),
                                   on_tap=lambda *_: self._turn(-1))
        self.read_btn = IconButton(icon="speaker", size_hint=(1, 1.0),
                                   bg_color=list(config.PALETTE["sun"]),
                                   icon_color=list(config.PALETTE["ink"]),
                                   on_tap=lambda *_: self._read_page())
        self.listen_btn = IconButton(icon="mic", size_hint=(1, 1.0),
                                     bg_color=list(config.PALETTE["mint"]),
                                     icon_color=list(config.PALETTE["ink"]),
                                     on_tap=lambda *_: self._listen_page())
        self.next_btn = IconButton(icon="next", size_hint=(1, 1.0),
                                   bg_color=list(config.PALETTE["mint"]),
                                   icon_color=list(config.PALETTE["ink"]),
                                   on_tap=lambda *_: self._turn(1))
        for b in (self.prev_btn, self.read_btn, self.listen_btn, self.next_btn):
            b.size_hint = (1, 1)
            nav.add_widget(b)
        side.add_widget(nav)
        self.reader.add_widget(side)

        # Comprehension check after the last page, before the book is mastered.
        self.check = BoxLayout(orientation="vertical", size_hint=(0.78, 0.72),
                               pos_hint={"right": 0.97, "center_y": 0.46}, spacing=dp(16))
        self.check_prompt = text_label("", dp(32), size_hint_y=None, height=dp(70))
        self.check.add_widget(self.check_prompt)
        self.check_row = GridLayout(cols=3, spacing=dp(18), size_hint_y=1)
        self.check.add_widget(self.check_row)

    # ------------------------------------------------------------------ #
    def refresh(self):
        if not app() or not app().session.profile:
            return
        self.mascot.idle()
        self.reader_mascot.idle()
        self._show_library()

    def on_back(self):
        if self.check.parent or self.reader.parent:
            self._show_library()
        else:
            super().on_back()

    def on_pre_leave(self, *args):
        self.text_box.stop()
        super().on_pre_leave(*args)

    def on_touch_down(self, touch):
        if (self.reader.parent and not self._finished
                and self.scene_card.collide_point(*touch.pos)):
            self._tap_toy(self.toy)
            return True
        return super().on_touch_down(touch)

    def _show_library(self):
        self.cancel_later()
        self.text_box.stop()
        if self.reader.parent:
            self.content.remove_widget(self.reader)
        if self.check.parent:
            self.content.remove_widget(self.check)
        if not self.library_scroll.parent:
            self.content.add_widget(self.library_scroll)
        if not self.mascot.parent:
            self.content.add_widget(self.mascot)
        self.title_lbl.text = self.title
        self.library.clear_widgets()
        session = app().session
        mastery = session.progress.item_mastery(session.pid, self.STAGE)
        forest = session.progress.item_mastery(session.pid, 3)
        forest_words = {item.label.lower(): item.id for item in app().content.items(3)}
        for book in app().content.items(self.STAGE):
            done = mastery.get(book.id, 0) >= config.MASTERY_THRESHOLD
            needs = set(book.data.get("needs") or [])
            for page in book.data.get("pages", []):
                for word in page.get("text", "").replace(".", " ").replace("!", " ").replace(",", " ").split():
                    phonics_id = forest_words.get(word.lower())
                    if phonics_id:
                        needs.add(phonics_id)
            missing = [need for need in sorted(needs) if forest.get(need, 0) < config.MASTERY_THRESHOLD]
            locked = bool(missing)
            self.library.add_widget(_Book(
                book, self._make_open(book), done, locked=locked,
                missing=missing[0] if missing else "",
            ))
        self.later(lambda: self.mascot.say(NAV_LINES["greet_story"], key="greet_story"), 0.3)

    def _make_open(self, book):
        def handler(tile):
            self._open_book(book)
        return handler

    # ------------------------------------------------------------------ #
    def _open_book(self, book: ContentItem):
        self.cancel_later()
        self._book = book
        self._page = 0
        self._finished = False
        self.content.remove_widget(self.library_scroll)
        self.content.remove_widget(self.mascot)
        self.content.add_widget(self.reader)
        self.title_lbl.text = book.label
        app().audio.play_sfx("page")
        self._render_page()

    def _pages(self):
        return self._book.data.get("pages", []) if self._book else []

    def _render_page(self):
        pages = self._pages()
        if not pages:
            return
        self.cancel_later()
        self._page = max(0, min(self._page, len(pages) - 1))
        page = pages[self._page]
        art = card_image(f"{self._book.id}_p{self._page}")
        if art:
            self.scene_img.set_source(art)
            self.scene_card.opacity = 0.3
            Animation(opacity=1, d=0.3).start(self.scene_card)
        inter = page.get("interactive") or {}
        icon = inter.get("icon", "")
        src = (content_icon(icon) or ui_image(icon)) if icon else None
        # The painting already shows the story object. A second copy in the
        # corner made the child see two ships. Tap the painting instead.
        self.toy.source = src or ""
        self.toy.opacity = 0
        self.toy.disabled = True
        self.toy_says.opacity = 0
        self.page_text.text = f"Page {self._page + 1} of {len(pages)}"
        self.next_btn.icon = "check" if self._page == len(pages) - 1 else "next"
        self.text_box.set_words(page.get("words", page.get("text", "").split()))
        session = app().session
        if session.needs_support(self.STAGE, self._book):
            self.later(self._read_page, 0.35)
        else:
            self.page_text.text += " - your turn to read!"

    def _listen_page(self):
        pages = self._pages()
        if not pages or self._finished or self._listening:
            return
        from readingland.core.listen import listener_ready, mic_allowed, request_mic
        if not listener_ready():
            self.page_text.text = "The listening helper is not ready on this tablet."
            return
        if not mic_allowed():
            self.page_text.text = "Ask a grown-up to allow the microphone."
            request_mic(lambda: self.later(lambda: self._listen_page() if mic_allowed() else None, 0))
            return
        self._listening = True
        self.text_box.stop()
        self._listen_expected = pages[self._page].get("text", "")
        self.page_text.text = "Read this page out loud. Tap a word to hear it."
        prompt = app().audio.voice_path("read")
        if prompt:
            app().audio.narrate("Read.", key="read")
            self.later(self._begin_listen, app().audio.clip_length(prompt, 0.8) + 0.2)
        else:
            self._begin_listen()

    def _begin_listen(self):
        if not self._listening:
            return
        self.page_text.text = "I am listening."
        expected = getattr(self, "_listen_expected", "")
        import threading
        from readingland.core.listen import listen_once

        def work():
            from kivy.clock import Clock

            def partial(text):
                Clock.schedule_once(lambda *_: self._heard_partial(text), 0)

            heard = listen_once(10.0, on_partial=partial, prompt=expected)
            Clock.schedule_once(lambda *_: self._heard_page(expected, heard), 0)

        threading.Thread(target=work, daemon=True).start()

    def _heard_partial(self, heard):
        if not self._listening or not heard:
            return
        from readingland.core.speech import score_reading
        expected = getattr(self, "_listen_expected", "")
        score = score_reading(expected, heard)
        self.text_box.mark_reading(score.matched, score.missed, final=False)
        stuck = [word for word in score.missed if word not in ("a", "the", "i")]
        heard_count = len(score.matched) + len(score.missed)
        # Hint on screen only. Sounding the word out now would play into the
        # microphone and spoil the reading that is still being heard.
        if stuck and heard_count >= 2:
            self.page_text.text = f"Try this word: {stuck[0]}."

    def _heard_page(self, expected, heard):
        self._listening = False
        if not heard:
            self.page_text.text = "I could not hear a reading. Tap the microphone and try again."
            return
        from readingland.core.speech import score_reading
        score = score_reading(expected, heard)
        self.text_box.mark_reading(score.matched, score.missed)
        if self._book:
            app().session.db.log_event(
                app().session.pid, "reading", stage=self.STAGE, item_id=self._book.id,
                correct=score.passed, payload=",".join(score.missed),
            )
        if score.passed and not score.missed:
            self.page_text.text = "Fantastic reading!"
            self.reader_mascot.say("Fantastic reading!", key="ln_fantastic_reading", kind="happy")
        elif score.passed:
            missed = ", ".join(score.missed[:3])
            self.page_text.text = f"Almost! Try this little word: {missed}."
            self._coach_word(score.missed[0])
        else:
            missed = ", ".join(score.missed[:3])
            self.page_text.text = f"Try these words again: {missed}."
            self._coach_word(score.missed[0] if score.missed else "")

    def _coach_word(self, word):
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
            self.reader_mascot.say(NAV_LINES["retry_read"], key="retry_read", kind="encourage")

    def _read_page(self):
        if self._pages() and not self._finished:
            self.reader_mascot.react("talk")
            self.text_box.read()

    def _tap_toy(self, toy):
        inter = self._pages()[self._page].get("interactive") or {}
        says = inter.get("tap_says", "")
        app().audio.play_sfx("pop")
        (Animation(opacity=0.6, d=0.1) + Animation(opacity=1, d=0.2)).start(toy)
        particles.star_pop(self.effects, toy.center, count=6)
        self.toy_lbl.text = says
        Animation.cancel_all(self.toy_says)
        self.toy_says.opacity = 1
        (Animation(opacity=1, d=1.4) + Animation(opacity=0, d=0.4)).start(self.toy_says)
        audio = app().audio
        if says and all(audio.word_path(w) for w in says.split()):
            audio.narrate(says)
        elif inter.get("icon") and audio.word_path(inter["icon"]):
            audio.narrate(inter["icon"])
        self.reader_mascot.react()

    def _turn(self, direction: int):
        if self._finished:
            return
        pages = self._pages()
        new_page = self._page + direction
        if new_page < 0:
            self._show_library()
            return
        if new_page >= len(pages):
            if self._book and self._book.data.get("check") and not self._finished:
                self._ask_check()
            else:
                self._finish_book()
            return
        self._page = new_page
        app().audio.play_sfx("page")
        self._render_page()

    def _ask_check(self):
        """After the last page, the child matches the story sentence to a picture."""
        check = self._book.data.get("check") or {}
        self.cancel_later()
        self.text_box.stop()
        if self.reader.parent:
            self.content.remove_widget(self.reader)
        if not self.check.parent:
            self.content.add_widget(self.check)
        prompt = check.get("prompt", "")
        self.check_prompt.text = prompt or "Find the picture from the story."
        self.check_row.clear_widgets()
        answer = check.get("answer")
        for icon in check.get("choices", []):
            tile = GlyphTile(glyph="", emoji="", image=content_icon(icon) or "",
                             on_tap=self._make_check_handler(icon, answer))
            tile.bg_color = list(config.PALETTE["cream"])
            self.check_row.add_widget(tile)
        if prompt:
            app().audio.narrate(prompt)
        self.title_lbl.text = "What happened?"

    def _make_check_handler(self, icon, answer):
        def handler(tile):
            if icon == answer:
                self._finish_book()
            else:
                app().audio.play_sfx("wrong")
                app().session.answer(self.STAGE, self._book, False)
                self.reader_mascot.say(NAV_LINES["retry_read"], key="retry_read", kind="encourage")
        return handler

    def _finish_book(self):
        self._finished = True
        self.cancel_later()
        self.text_box.stop()
        if self.check.parent:
            self.check_prompt.text = "The end!"
            self.check_row.clear_widgets()
        self.page_text.text = "The end!"
        self.reader_mascot.say(NAV_LINES["finish_book"], key="finish_book", kind="celebrate")
        outcome = app().session.answer(self.STAGE, self._book, True,
                                       steps=config.MASTERY_THRESHOLD)
        self.star_counter.bump(outcome.result.stars_awarded)
        self.celebrate(big=True)
        self.show_reward(outcome)
        self.later(self._show_library, 3.2)
