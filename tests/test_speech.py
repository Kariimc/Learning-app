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
