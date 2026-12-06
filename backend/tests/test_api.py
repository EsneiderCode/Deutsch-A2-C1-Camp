import io

from deutsch_hub import anki


def test_roadmap_and_lesson_do_not_leak_answers(client):
    r = client.get("/api/roadmap").json()
    assert r["levels"][0]["modules"][0]["id"] == "a2-artikel-kasus"
    lesson = client.get("/api/lessons/a2-dativ").json()
    for ex in lesson["exercises"]:
        assert not {"answers", "answer", "solutions", "explanation"} & ex.keys()
    assert lesson["grammar_md"].startswith("#")


def test_check_exercise_and_progress(client):
    bad = client.post("/api/lessons/a2-dativ/exercises/dat-gap-03/check", json={"answer": ["mich"]}).json()
    assert not bad["correct"] and "mir" in bad["feedback"] and bad["explanation"]
    ok = client.post("/api/lessons/a2-dativ/exercises/dat-gap-03/check", json={"answer": ["mir"]}).json()
    assert ok["correct"] and ok["progress"]["exercises_solved"] == 1
    order = client.post("/api/lessons/a2-dativ/exercises/dat-order-01/check",
                        json={"answer": ["Ich", "zeige", "dem Techniker", "den Keller"]}).json()
    assert order["correct"]


def test_diagnostic_builds_plan(client):
    d = client.get("/api/diagnostic/a1-a2").json()
    assert "answer" not in d["questions"][0]
    res = client.post("/api/diagnostic/a1-a2", json={"answers": {}}).json()  # nothing answered = all wrong
    assert res["total"] == 28 and res["plan"]
    assert any(p["lesson_id"] == "a2-dativ" for p in res["plan"])
    assert client.get("/api/roadmap").json()["diagnostic"]["total"] == 28


def test_library_and_reader(client):
    lib = client.get("/api/library").json()
    ids = {t["id"] for t in lib["texts"]}
    assert {"max-und-moritz-1", "bremer-stadtmusikanten-a2"} <= ids
    t = client.get("/api/library/bremer-stadtmusikanten-a2").json()
    assert t["paragraphs"] and 0 <= t["coverage"]["known_pct"] <= 100
    word = client.get("/api/lookup", params={"word": "Mühle", "lemma": "Mühle", "pos": "NOUN", "text_id": "bremer-stadtmusikanten-a2"}).json()
    assert word["es_context"] == "molino" and word["gender"] == "f" and word["plural"] == "Mühlen"


def test_known_words_raise_coverage(client):
    before = client.get("/api/library/bremer-stadtmusikanten-a2").json()["coverage"]["known_pct"]
    client.post("/api/words/status", json={"lemma": "Esel", "status": "known"})
    after = client.get("/api/library/bremer-stadtmusikanten-a2").json()["coverage"]["known_pct"]
    assert after > before


def test_reader_card_review_and_anki_roundtrip(client):
    card = client.post("/api/cards", json={"kind": "noun", "lemma": "Mühle", "gender": "f", "plural": "Mühlen", "es": "molino",
                                           "context_de": "Er hat Säcke zur Mühle getragen.", "text_id": "bremer-stadtmusikanten-a2"}).json()
    assert "Mühle" in card["front"] and "zur Mühle" in card["front"]
    due = client.get("/api/review/due").json()["cards"]
    assert due[0]["id"] == card["id"] and set(due[0]["intervals"]) == {"again", "hard", "good", "easy"}
    client.post(f"/api/review/{card['id']}", json={"grade": "good"})
    assert client.get("/api/review/due").json()["cards"] == []

    csv_text = client.get("/api/anki/export", params={"format": "csv"}).text
    assert csv_text.startswith("#separator:tab") and "molino" in csv_text
    apkg = client.get("/api/anki/export", params={"format": "apkg"}).content
    pairs = anki.parse_apkg(apkg)
    assert any("Mühle" in f for f, _ in pairs)


def test_verb_card_without_forms_becomes_word(client):
    c = client.post("/api/cards", json={"kind": "verb", "lemma": "jappen", "es": "jadear"}).json()
    assert c["kind"] == "word"


def test_anki_import_csv(client):
    data = "#separator:tab\nder Tisch\tla mesa\ndie Lampe\tla lámpara\n".encode()
    r = client.post("/api/anki/import", files={"file": ("mazo.txt", io.BytesIO(data), "text/plain")}, data={"deck": "vocab"}).json()
    assert r == {"imported": 2, "skipped": 0}
    r2 = client.post("/api/anki/import", files={"file": ("mazo.txt", io.BytesIO(data), "text/plain")}, data={"deck": "vocab"}).json()
    assert r2["imported"] == 0


def test_lesson_cards_to_srs(client):
    r = client.post("/api/lessons/a2-genus/cards/add-all").json()
    assert r["added"] == r["total"] > 0
    assert client.get("/api/stats").json()["srs"]["total"] == r["total"]


def test_diagnostic_cannot_be_gamed_by_always_same_option(client):
    d = client.get("/api/diagnostic/a1-a2").json()
    for k in range(3):
        res = client.post("/api/diagnostic/a1-a2", json={"answers": {q["id"]: k for q in d["questions"]}}).json()
        assert res["pct"] < 50


def test_choice_with_empty_answer_is_wrong_not_500(client):
    r = client.post("/api/lessons/a2-dativ/exercises/dat-ch-01/check", json={"answer": ""})
    assert r.status_code == 200 and r.json()["correct"] is False
