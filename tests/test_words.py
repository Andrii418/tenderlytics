import pytest

from tenderlytics.words import learn_words, stem, stems


@pytest.mark.parametrize(
    "words",
    [
        ("sprzątamy", "sprzątanie", "Sprzątania"),
        ("szkoły", "szkół", "szkołach"),
        ("Kraków", "Krakowie", "krakowa"),
        ("drogi", "drogowych", "dróg"),
        ("system", "systemów"),
    ],
)
def test_forms_of_a_word_have_one_stem(words):
    assert len({stem(word) for word in words}) == 1


def test_similar_words_stay_apart():
    assert stem("szkolenia") != stem("szkoły")
    assert stem("sprzęt") != stem("sprzątanie")


def test_short_words_and_numbers_are_ignored():
    assert stems("Do 12 szkół w 2027 r.") == {"szkol"}


def test_words_point_to_categories():
    tenders = [("sprzątanie biura", "90910000")] * 40 + [("czystość w biurze", "90910000")] * 20
    tenders += [(f"dostawa {name}", "15000000") for name in ("chleba", "mleka", "mięsa")] * 200
    tenders += [("jednorazowy zakup", "15000000")]
    words = learn_words(tenders)
    assert words["sprzat"][1].keys() == {"9091"}
    assert words["czystos"][1]["9091"] > 0.8
    assert words["sprzat"][0] > 2
    assert words["dostaw"] == [0, {}]
    assert stem("jednorazowy") not in words
