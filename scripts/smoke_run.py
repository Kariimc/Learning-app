#!/usr/bin/env python3
"""Headless smoke test: build the real app, drive it through every screen,
capture screenshots, then exit cleanly. Run under a virtual display:

    xvfb-run -s "-screen 0 1280x800x24" python scripts/smoke_run.py

Uses a throwaway database. Exits non-zero if any screen fails to build or a
navigation step raises.
"""
import os
import sys
import tempfile

os.environ.setdefault("KIVY_NO_ARGS", "1")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kivy.config import Config  # noqa: E402

Config.set("graphics", "width", "1280")
Config.set("graphics", "height", "800")

from kivy.clock import Clock  # noqa: E402

from readingland.app import ReadingLandApp  # noqa: E402

SHOTS_DIR = os.path.join(os.path.dirname(__file__), "..", "screenshots")
os.makedirs(SHOTS_DIR, exist_ok=True)

errors = []


class SmokeApp(ReadingLandApp):
    user_data_dir = tempfile.mkdtemp(prefix="readingland-smoke-")

    def on_start(self):
        prof = self.session.profiles.create("Smoke Kid", avatar="reading_rabbit")
        self.session.set_profile(prof.id)

        # Pre-seed some progress so dashboards/rewards have data to render.
        for letter in ["A", "B", "C", "D", "E"]:
            item = self.content.item(2, letter)
            for _ in range(3):
                self.session.answer(2, item, True)

        self._steps = [
            "splash", "profiles", "home", "stage1", "stage2", "stage3",
            "stage4", "stage5", "stage6", "tracing", "rewards", "parent", "home",
        ]
        self._i = 0
        Clock.schedule_once(self._tick, 0.5)

    def _tick(self, dt):
        if self._i >= len(self._steps):
            print("SMOKE OK: visited", len(self._steps), "screens")
            self.stop()
            return
        name = self._steps[self._i]
        try:
            self.sm.current = name
            print("visited", name)
        except Exception as exc:  # noqa: BLE001
            errors.append((name, repr(exc)))
            print("ERROR on", name, repr(exc))
        Clock.schedule_once(self._shoot, 1.0)

    def _shoot(self, dt):
        from kivy.core.window import Window
        name = self._steps[self._i]
        shot = Window.screenshot(name=os.path.join(SHOTS_DIR, f"{self._i:02d}_{name}.png"))
        os.replace(shot, os.path.join(SHOTS_DIR, f"{self._i:02d}_{name}.png"))
        self._i += 1
        Clock.schedule_once(self._tick, 0.1)


if __name__ == "__main__":
    SmokeApp().run()
    if errors:
        print("SMOKE FAILED:", errors)
        sys.exit(1)
    sys.exit(0)
