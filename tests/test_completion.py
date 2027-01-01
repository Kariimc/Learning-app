"""The finished build: every activity has its art, voice and sound."""
import os

from readingland import config
from readingland.core.audio import AudioManager
from readingland.ui import assets


def test_every_sfx_and_music_track_ships():
    for name in ("tap", "pop", "correct", "wrong", "chest", "page", "locked",
                 "sticker", "badge", "levelup"):
        assert config.asset_file_exists(os.path.join(config.ASSETS_DIR, "audio", "sfx", name + ".wav")), name
    for name in ("theme", "celebrate"):
        assert config.asset_file_exists(os.path.join(config.ASSETS_DIR, "audio", "music", name + ".ogg")), name


def test_stage_one_and_phonics_have_voice(content):
    am = AudioManager(enabled=False)
    for it in content.items(1):
        assert am.word_path(it.label), it.id
    assert len(content.items(3)) >= 18
    ids = {it.id for it in content.items(3)}
    for word in ("sheep", "ship", "fish", "shell", "chick", "bath", "bee", "boat", "rain", "play", "sings", "moon", "night", "kite", "frog", "jump"):
        assert word in ids
    for it in content.items(3):
        assert am.word_path(it.label), it.id
        for ph in it.data["phonemes"]:
            assert am.voice_path(f"sound_{ph}"), ph
    for it in content.items(4):
        assert am.word_path(it.label), it.id
        icon = it.data.get("icon")
        if icon:
            assert assets.content_icon(icon) or assets.character_image(icon), icon


def test_story_books_use_taught_spellings(content):
    from readingland.core.decodable import sight_words, taught_graphemes, word_is_decodable
    taught = taught_graphemes(content)
    sight = sight_words(content)
    for book in content.items(6):
        assert len(book.data["pages"]) >= 4
        for page in book.data["pages"]:
            for word in page["text"].replace(".", " ").replace("!", " ").replace(",", " ").split():
                key = "".join(ch for ch in word.lower() if ch.isalpha())
                assert word_is_decodable(key, taught, sight), f"{book.id}: {word}"


def test_sentences_use_taught_spellings(content):
    from readingland.core.decodable import sight_words, taught_graphemes, word_is_decodable
    taught = taught_graphemes(content)
    sight = sight_words(content)
    assert not word_is_decodable("moon", taught - {"oo"}, sight)
    assert not word_is_decodable("kite", taught - {"silent_e"}, sight)
    for sentence in content.items(5):
        for word in sentence.data.get("words") or sentence.label.split():
            key = "".join(ch for ch in word.lower() if ch.isalpha())
            assert word_is_decodable(key, taught, sight), f"{sentence.id}: {word}"


def test_story_pages_have_art_and_a_tappable_object(content):
    am = AudioManager(enabled=False)
    for book in content.items(6):
        for n, page in enumerate(book.data["pages"]):
            assert assets.card_image(f"{book.id}_p{n}")
            icon = page["interactive"]["icon"]
            assert assets.content_icon(icon) or assets.ui_image(icon), icon
        check = book.data["check"]
        assert check["answer"] in check["choices"]
        for icon in check["choices"]:
            assert assets.content_icon(icon), icon
        for word in check["prompt"].split():
            word = word.strip(".!,").lower()
            if word:
                assert am.word_path(word), word


def test_finishing_a_book_masters_it(session):
    book = session.content.items(6)[0]
    out = session.answer(6, book, True, steps=config.MASTERY_THRESHOLD)
    assert out.result.mastered_now
    assert "story_reader" in [g.reward_id for g in out.new_rewards]


def test_daily_chest_gives_a_sticker(session):
    item = session.content.item(2, "A")
    for _ in range(config.DAILY_GOAL_ACTIVITIES):
        session.answer(2, item, False)
    grant = session.rewards.claim_daily_chest(session.pid)
    assert grant.kind == "sticker"
    assert session.rewards.claim_daily_chest(session.pid) is None


def test_switching_child_logs_the_previous_session(session):
    first = session.pid
    other = session.profiles.create("Sibling")
    session.set_profile(other.id)
    rows = session.db.query_all("SELECT * FROM events WHERE profile_id=? AND kind='session'", (first,))
    assert len(rows) == 1


def test_parent_settings_and_reset(session):
    item = session.content.items(1)[0]
    for _ in range(3):
        session.answer(1, item, True)
    session.set_setting("daily_goal", 3)
    assert session.daily_goal()["complete"]
    session.progress.reset(session.pid)
    assert session.stars() == 0
    assert session.stage_summary(1).mastered == 0
    assert session.progress.is_unlocked(session.pid, 1)


def test_support_fades_once_mastered(session):
    item = session.content.items(5)[0]
    assert session.needs_support(5, item)
    for _ in range(config.MASTERY_THRESHOLD):
        session.answer(5, item, True)
    assert not session.needs_support(5, item)
