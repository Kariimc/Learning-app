"""Stage 4 - Word Town (first word reading).

The mascot shows a picture and asks the child to find the matching *word*. Tiles
show the word text (with a faint emoji) so the child links spelling to meaning.
"""
from .. import config
from ..core.content import ContentItem
from ._matching import MatchingStageScreen


class Stage4Screen(MatchingStageScreen):
    STAGE = 4
    GUIDE = "penny_penguin"
    ACCENT = config.PALETTE["coral"]
    bg_image_key = "words"

    def prompt_text(self, item: ContentItem) -> str:
        if self.cue_image(item):
            return "Which word matches the picture?"
        from .base import app
        if not app().audio.enabled:
            return f"Find the word \"{item.label}\"."
        return "Listen and find the word!"

    def narration_key(self, item: ContentItem) -> str:
        return item.label.lower()   # every word has a real Mabel recording

    def tile_glyph(self, item: ContentItem) -> str:
        return item.label  # the word itself

    def tile_emoji(self, item: ContentItem) -> str:
        return ""

    def cue_image(self, item: ContentItem):
        from ..ui.assets import character_image, content_icon
        if item.data.get("kind") == "sight":
            return None
        icon = item.data.get("icon") or item.id
        return content_icon(icon) or character_image(icon)
