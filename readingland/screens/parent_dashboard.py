"""Parent dashboard + child-lock gate.

``ParentGate`` is a quick multiplication challenge that keeps pre-readers out.
The dashboard shows the local analytics report (progress, accuracy, streak, time,
per-stage breakdown, recent activity) and basic profile/settings management.

Everything is computed on-device from the local SQLite log - nothing is uploaded.
"""
from __future__ import annotations

import random
from typing import Callable

from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.modalview import ModalView
from kivy.uix.scrollview import ScrollView

from .. import config
from ..ui import sky, theme
from ..ui.widgets import BigButton, RoundedCard, text_label
from .base import BaseScreen, app


class ParentGate(ModalView):
    """A simple math gate. 'For grown-ups: what is A x B?'"""

    def __init__(self, on_success: Callable, **kwargs):
        super().__init__(size_hint=(0.6, 0.7), auto_dismiss=True,
                         background_color=(0, 0, 0, 0), **kwargs)
        self._on_success = on_success
        self.a, self.b = random.randint(3, 9), random.randint(3, 9)
        self.answer = self.a * self.b

        card = RoundedCard(orientation="vertical", padding=dp(18), spacing=dp(12))
        card.bg_color = list(config.PALETTE["cream"])
        card.add_widget(text_label("For grown-ups", dp(40), size_hint=(1, 0.2)))
        self.question = text_label("", dp(34), size_hint=(1, 0.2))
        card.add_widget(self.question)
        self.grid = GridLayout(cols=2, spacing=dp(12), size_hint=(1, 0.6))
        card.add_widget(self.grid)
        self.add_widget(card)
        self._roll()

    def _roll(self):
        self.question.text = f"What is {self.a} x {self.b}?"
        self.grid.clear_widgets()
        for val in self._options():
            self.grid.add_widget(BigButton(text=str(val), size_hint=(1, 1),
                                           bg_color=list(config.PALETTE["sky"]),
                                           on_tap=self._make_check(val)))

    def _options(self):
        opts = {self.answer}
        while len(opts) < 4:
            o = self.answer + random.randint(-12, 12)
            if o > 0:
                opts.add(o)
        opts = list(opts)
        random.shuffle(opts)
        return opts

    def _make_check(self, val):
        def handler(btn):
            if val == self.answer:
                self.dismiss()
                self._on_success()
            else:
                self.a, self.b = random.randint(3, 9), random.randint(3, 9)
                self.answer = self.a * self.b
                self._roll()
        return handler


class ParentDashboardScreen(BaseScreen):
    title = "Parent Dashboard"

    def build(self):
        self.bg_top = config.PALETTE["ink"]
        self.bg_bottom = config.PALETTE["sky_deep"]
        self.scroll = ScrollView(size_hint=(1, None), pos_hint={"x": 0, "y": 0},
                                 do_scroll_x=False)
        self.bind(height=lambda *_: setattr(self.scroll, "height", self.height - dp(104)))
        self.scroll.height = self.height - dp(104)
        self.column = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(14),
                                padding=dp(18))
        self.column.bind(minimum_height=self.column.setter("height"))
        self.scroll.add_widget(self.column)
        self.content.add_widget(self.scroll)

    def on_back(self):
        app().go("home")

    def refresh(self):
        if not app().session.profile:
            app().go("profiles")
            return
        report = app().session.analytics.report(app().session.pid)
        self.column.clear_widgets()

        self.column.add_widget(self._heading(f"{report.profile_name}'s progress"))
        self.column.add_widget(text_label(report.practice_next, dp(26),
                                          size_hint=(1, None), height=dp(48)))
        self.column.add_widget(self._kpi_clouds(report))
        self.column.add_widget(self._heading("Progress by land"))
        self.column.add_widget(self._land_clouds(report))
        self.column.add_widget(self._heading("Sounds learned"))
        self.column.add_widget(text_label(self._sounds_learned(), dp(22),
                                          size_hint=(1, None), height=dp(72)))
        self.column.add_widget(self._heading("Recent activity"))
        for w in self._activity_lines(report):
            self.column.add_widget(w)
        self.column.add_widget(self._heading("Settings"))
        self.column.add_widget(self._settings_row())

    # ------------------------------------------------------------------ #
    # Every figure stands on its own cloud. The cream cards this replaced
    # were panels laid over the sky — the method Kariim rejected outright.
    # ------------------------------------------------------------------ #
    def _heading(self, text):
        return text_label(text, dp(34), size_hint=(1, None), height=dp(56))

    def _kpi_clouds(self, report):
        kpis = [
            (f"{report.overall_percent}%", "Overall progress"),
            (report.current_stage_title, "Current land"),
            (str(report.total_stars), "Stars earned"),
            (f"{round(report.accuracy * 100)}%", "Accuracy"),
            (f"{report.items_mastered}/{report.items_total}", "Items mastered"),
            (f"{report.active_days_streak}", "Day streak"),
            (f"{report.minutes_last_7_days} min", "Time, 7 days"),
        ]
        grid = GridLayout(cols=4, size_hint=(1, None), spacing=dp(4))
        grid.bind(minimum_height=grid.setter("height"))
        for i, (value, name) in enumerate(kpis):
            grid.add_widget(sky.Standing(label=value, caption=name,
                                         which=(i % 2) + 1, size_hint=(1, None),
                                         height=dp(160),
                                         label_size=dp(30)))
        return grid

    def _land_clouds(self, report):
        grid = GridLayout(cols=3, size_hint=(1, None), spacing=dp(4))
        grid.bind(minimum_height=grid.setter("height"))
        keys = {st["id"]: st["key"] for st in config.STAGES}
        for i, s in enumerate(report.stage_breakdown):
            art = sky.land_art(keys.get(s["stage"], ""))
            note = f"{s['mastered']}/{s['total']}  ({s['percent']}%)"
            if not s["unlocked"]:
                note = "Locked - " + note
            grid.add_widget(sky.Standing(art=art or None, label=s["title"],
                                         caption=note, which=(i % 2) + 1,
                                         caption_color=list(config.PALETTE["ink"]),
                                         dim=not s["unlocked"], size_hint=(1, None),
                                         height=dp(280), label_size=dp(26),
                                         progress=s["percent"] / 100 if s["unlocked"] else None,
                                         progress_color=config.STAGE_COLORS[s["stage"]]))
        return grid

    def _activity_lines(self, report):
        """Plain lines on the sky. A parent reads words, not glyphs — the
        ticks and flames here rendered as empty boxes on this laptop."""
        if not report.recent_activity:
            return [Label(text="No activity yet.", font_size=theme.FONT_BODY,
                          color=config.PALETTE["ink"], size_hint=(1, None),
                          height=dp(40))]
        out = []
        for a in report.recent_activity[:16]:
            out.append(text_label(f"{a['when']}   {self._describe(a)}", dp(22),
                                  size_hint=(1, None), height=dp(32)))
        return out

    def _sounds_learned(self):
        session = app().session
        mastery = session.progress.item_mastery(session.pid, 3)
        learned = [
            item.label for item in app().content.items(3)
            if mastery.get(item.id, 0) >= config.MASTERY_THRESHOLD
        ]
        books = session.progress.item_mastery(session.pid, 6)
        read = [
            book.label for book in app().content.items(6)
            if books.get(book.id, 0) >= config.MASTERY_THRESHOLD
        ]
        sound_line = "Sounds: " + (", ".join(learned) if learned else "none yet")
        book_line = "Books read: " + (", ".join(read) if read else "none yet")
        return sound_line + "\n" + book_line

    def _describe(self, a):
        stage = config.STAGE_BY_ID.get(a["stage"])
        if a["kind"] == "stage_unlock" and stage:
            return f"Unlocked {stage['title']}"
        if a["kind"] == "reading":
            stage = config.STAGE_BY_ID.get(a["stage"])
            where = stage["title"] if stage else "Reading"
            missed = (a.get("payload") or "").replace(",", ", ")
            if a["correct"] and not missed:
                mark = "read every word"
            elif a["correct"]:
                mark = "read the naming words"
            else:
                mark = "needs another try"
            if missed:
                return f"{where}: read aloud ({mark}: {missed})"
            return f"{where}: read aloud ({mark})"
        if a["kind"] == "reward":
            from ..core.rewards import BADGES, STICKERS
            kind, _, rid = (a["item"] or "").partition(":")
            info = {"sticker": STICKERS, "badge": BADGES}.get(kind, {}).get(rid)
            name = info["name"] if info else ("Daily chest" if kind == "chest"
                                              else rid.replace("_", " ").title())
            return f"Earned {name}"
        item = app().content.item(a["stage"], a["item"]) if stage else None
        label = item.label if item else (a["item"] or "")
        mark = "right" if a["correct"] else "try again"
        where = stage["title"] if stage else ""
        return f"{where}: {label} ({mark})"

    def _settings_row(self):
        a = app()
        session = a.session
        audio_on = a.audio.enabled
        calm = session.setting("reduce_motion", False)
        goal = session.rewards.daily_goal_size(session.pid)
        grid = GridLayout(cols=2, size_hint=(0.8, None), pos_hint={"center_x": 0.5},
                          spacing=dp(14))
        grid.bind(minimum_height=grid.setter("height"))
        buttons = [
            (f"Sound: {'On' if audio_on else 'Off'}", "mint", self._toggle_audio),
            ("Switch child", "sky", lambda: a.go("profiles")),
            (f"Calm motion: {'On' if calm else 'Off'}", "mint", self._toggle_calm),
            (f"Daily goal: {goal}", "sun", self._next_goal),
            (self._start_label(), "sky", self._next_start),
            ("Rename child", "sky", self._rename),
            ("Reset progress", "coral", lambda: self._confirm(
                f"Reset all progress for {session.profile.name}?", self._reset)),
            ("Remove child", "coral", lambda: self._confirm(
                f"Remove {session.profile.name} and all their progress?", self._remove)),
        ]
        for text, col, fn in buttons:
            grid.add_widget(BigButton(text=text, size_hint=(1, None), height=theme.touch_size(),
                                      font_size=dp(28), bg_color=list(config.PALETTE[col]),
                                      on_tap=lambda _b, fn=fn: fn()))
        return grid

    def _toggle_audio(self):
        app().set_sound(not app().audio.enabled)
        self.refresh()

    def _toggle_calm(self):
        s = app().session
        calm = not s.setting("reduce_motion", False)
        s.set_setting("reduce_motion", calm)
        ev = getattr(self, "_cloud_ev", None)
        if ev:
            ev.cancel()
            self._cloud_ev = None
        if self.sky is not None:
            if calm:
                self.sky.stop()
            else:
                from kivy.clock import Clock
                self.sky.start()
                self._cloud_ev = Clock.schedule_interval(self._drift_clouds, 1 / 30.0)
        self.refresh()

    def _start_label(self):
        opened = 1
        for stage in config.STAGES:
            if app().session.progress.is_unlocked(app().session.pid, stage["id"]):
                opened = stage["id"]
        title = config.STAGE_BY_ID[opened]["title"]
        return f"Lands open through: {title}"

    def _next_start(self):
        session = app().session
        opened = 1
        for stage in config.STAGES:
            if session.progress.is_unlocked(session.pid, stage["id"]):
                opened = stage["id"]
        nxt = opened + 1 if opened < len(config.STAGES) else opened
        if nxt != opened:
            session.progress.place_through(session.pid, nxt)
            session.rewards.evaluate_milestones(session.pid)
        self.refresh()

    def _next_goal(self):
        s = app().session
        sizes = [3, 5, 10, 15]
        cur = s.rewards.daily_goal_size(s.pid)
        nxt = sizes[(sizes.index(cur) + 1) % len(sizes)] if cur in sizes else sizes[1]
        s.set_setting("daily_goal", nxt)
        self.refresh()

    def _dialog(self, title, body, ok_text, on_ok):
        modal = ModalView(size_hint=(0.6, 0.5), auto_dismiss=True, background_color=(0, 0, 0, 0))
        card = RoundedCard(orientation="vertical", padding=dp(20), spacing=dp(14))
        card.add_widget(text_label(title, dp(30)))
        if body is not None:
            card.add_widget(body)
        row = BoxLayout(size_hint_y=None, height=theme.touch_size(), spacing=dp(14))
        row.add_widget(BigButton(text="Cancel", size_hint=(1, 1), font_size=dp(28),
                                 bg_color=list(config.PALETTE["sky"]),
                                 on_tap=lambda *_: modal.dismiss()))

        def ok(*_):
            modal.dismiss()
            on_ok()
        row.add_widget(BigButton(text=ok_text, size_hint=(1, 1), font_size=dp(28),
                                 bg_color=list(config.PALETTE["mint"]), on_tap=ok))
        card.add_widget(row)
        modal.add_widget(card)
        modal.open()
        return modal

    def _confirm(self, text, fn):
        self._dialog(text, None, "Yes", fn)

    def _rename(self):
        from kivy.uix.textinput import TextInput
        s = app().session
        field = TextInput(multiline=False, font_size=dp(32), font_name=theme.font(),
                          size_hint_y=None, height=dp(64), padding=dp(10),
                          write_tab=False)
        field._refresh_line_options()
        field.text = s.profile.name

        def save():
            s.profiles.rename(s.pid, field.text)
            s.profile = s.profiles.get(s.pid)
            self.refresh()
        self._dialog("Child's name", field, "Save", save)
        # Kivy can draw the first frame of a TextInput at its default size.
        self.later(field._refresh_line_options, 0.1)

    def _reset(self):
        s = app().session
        s.progress.reset(s.pid)
        self.star_counter.count = 0
        self.refresh()

    def _remove(self):
        s = app().session
        pid = s.pid
        s.profile = None
        s._session_start = None
        s.profiles.delete(pid)
        app().go("profiles")
