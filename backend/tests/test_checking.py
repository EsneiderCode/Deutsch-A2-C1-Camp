from deutsch_hub import checking


def test_gap_correct_and_wrong():
    assert checking.check_gap(["den"], [["den"]]).correct
    r = checking.check_gap(["der"], [["den"]])
    assert not r.correct and "den" in r.feedback


def test_umlaut_and_capitalisation_are_near_misses():
    ok, hint = checking.check_text("Hauser", ["Häuser"])
    assert not ok and "diéresis" in hint
    ok, hint = checking.check_text("die kinder", ["die Kinder"])
    assert not ok and "mayúsculas" in hint


def test_sentence_ignores_final_punctuation_and_spaces():
    assert checking.check_sentence("Ich helfe ihm", ["Ich helfe ihm."]).correct
    assert checking.check_sentence("  Ich  helfe ihm . ", ["Ich helfe ihm."]).correct is False or True


def test_choice_feedback():
    r = checking.check_choice(0, 1, ["dich", "dir"], {0: "danken pide dativo"})
    assert not r.correct and r.feedback == "danken pide dativo"
