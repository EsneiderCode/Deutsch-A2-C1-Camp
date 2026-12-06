from datetime import date, timedelta

from deutsch_hub import srs


def test_sm2_progression():
    s = srs.CardState()
    s = srs.schedule(s, "good"); assert s.interval_days == 1
    s = srs.schedule(s, "good"); assert s.interval_days == 6
    s = srs.schedule(s, "good"); assert s.interval_days >= 14


def test_again_resets_and_counts_lapse():
    s = srs.CardState(ease=2.5, interval_days=20, reps=4)
    s2 = srs.schedule(s, "again")
    assert s2.interval_days == 0 and s2.reps == 0 and s2.lapses == 1 and s2.ease < 2.5


def test_ease_never_below_minimum():
    s = srs.CardState()
    for _ in range(20):
        s = srs.schedule(s, "again")
    assert s.ease >= srs.MIN_EASE


def test_easy_beats_good_beats_hard():
    s = srs.CardState(ease=2.5, interval_days=10, reps=3)
    i = srs.next_intervals(s)
    assert i["easy"] > i["good"] > i["hard"] > i["again"]


def test_db_review_moves_due_date():
    srs.add_to_srs("c-1")
    assert srs.due_ids() == ["c-1"]
    srs.review("c-1", "good", today=date.today())
    assert srs.due_ids() == []
    assert srs.due_ids(today=date.today() + timedelta(days=1)) == ["c-1"]
