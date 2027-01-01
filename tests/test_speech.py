"""The read-aloud check scores words in order and names the words that were missed."""
from readingland.core.speech import score_reading


def test_full_sentence_passes():
    score = score_reading("The boat is in the rain.", "the boat is in the rain")
    assert score.passed
    assert score.missed == []


def test_missed_word_is_named():
    score = score_reading("The boat is in the rain.", "the boat is the rain")
    assert not score.passed
    assert score.missed == ["in"]


def test_extra_words_do_not_fail_a_complete_reading():
    score = score_reading("I see a ship.", "um I see a ship please")
    assert score.passed


def test_stretched_bee_still_counts():
    score = score_reading("I see a bee.", "I see a be")
    assert score.passed


def test_pronoun_i_counts_when_heard_as_eye():
    score = score_reading("I see a ship.", "eye see a ship")
    assert score.passed


def test_dropped_little_word_still_passes_but_is_named():
    score = score_reading("I see a ship.", "I see ship")
    assert score.passed
    assert score.missed == ["a"]


def test_missed_content_word_does_not_pass():
    score = score_reading("I see a ship.", "I see a boat")
    assert not score.passed
    assert "ship" in score.missed


def test_sound_forest_stays_on_the_current_word(session):
    first = session.content.items(3)[0]
    seen = {session.next_item(3).id for _ in range(6)}
    assert seen == {first.id}


def test_later_sentence_waits_for_its_phonics_word(session):
    # Master every sentence-stage item's earlier work is not required here:
    # the rain sentence must stay hidden until rain is mastered in Sound Forest.
    rain = session.content.item(5, "s_boat_rain")
    assert rain
    ids = {session.next_item(5).id for _ in range(40)}
    assert "s_boat_rain" not in ids
    forest = session.content.item(3, "rain")
    for _ in range(3):
        session.answer(3, forest, True)
    # Other later words may still block different sentences, but rain itself is ready.
    assert session.progress.item_mastery(session.pid, 3).get("rain", 0) >= 3
