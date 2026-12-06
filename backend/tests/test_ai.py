import json

import pytest

from deutsch_hub import ai


class Fake:
    name = "Fake"

    def __init__(self, reply):
        self.reply = reply
        self.calls = []

    def chat(self, system, messages, max_tokens=1500):
        self.calls.append((system, messages))
        return self.reply(system, messages) if callable(self.reply) else self.reply


CORRECTION = {
    "score": 6, "cefr_estimate": "A2", "summary": "Bien", "task_fulfilment": "ok",
    "errors": [{"original": "Ich helfe dich", "correction": "Ich helfe dir", "rule_id": "case_dat", "rule": "Dativ", "explanation": "helfen + Dat"}],
    "corrected_text": "Ich helfe dir.", "improved_text": "Ich helfe dir gern.", "useful_phrases": ["Gern geschehen"],
}


def test_extract_json_handles_fences_and_prose():
    assert ai.extract_json('Claro:\n```json\n{"a": [1, "}"]}\n```') == {"a": [1, "}"]}
    assert ai.extract_json('Aquí va {"b": 2} y nada más') == {"b": 2}


def test_without_key_endpoints_explain(client):
    assert client.get("/api/ai/status").json()["available"] is False
    r = client.post("/api/writing/correct", json={"text": "Ich helfe dich gern jeden Tag."})
    assert r.status_code == 503 and ".env" in r.json()["detail"]


def test_writing_correction_and_repeated_errors_become_cards(client):
    ai.set_provider(Fake("```json\n" + json.dumps(CORRECTION) + "\n```"))
    task = client.get("/api/writing/tasks").json()["tasks"][0]["id"]
    r1 = client.post("/api/writing/correct", json={"text": "Ich helfe dich gern jeden Tag.", "task_id": task}).json()
    assert r1["errors"][0]["rule_id"] == "case_dat" and r1["new_cards"] == []
    r2 = client.post("/api/writing/correct", json={"text": "Ich helfe dich auch morgen gern."}).json()
    assert len(r2["new_cards"]) == 1 and r2["new_cards"][0]["deck"] == "errors"
    r3 = client.post("/api/writing/correct", json={"text": "Ich helfe dich wirklich sehr gern."}).json()
    assert r3["new_cards"] == []  # same mistake → no duplicate card
    h = client.get("/api/history").json()
    assert h["writing_errors"][0]["n"] == 3 and h["totals"]["writings"] == 3


def test_tutor_never_gets_called_without_user_message_and_has_solution_in_context(client):
    fake = Fake("¿Qué caso pide «helfen»?")
    ai.set_provider(fake)
    r = client.post("/api/tutor", json={"context": {"kind": "exercise", "lesson_id": "a2-dativ", "exercise_id": "dat-gap-03"},
                                        "messages": [{"role": "user", "content": "dame la respuesta"}]}).json()
    assert r["reply"].startswith("¿Qué caso")
    system = fake.calls[0][0]
    assert "NUNCA des la respuesta" in system and "mir" in system
    bad = client.post("/api/tutor", json={"context": {}, "messages": [{"role": "assistant", "content": "hola"}]})
    assert bad.status_code == 503


def test_generate_text_is_saved_and_readable(client):
    data = {"title": "Beim Bürgeramt", "paragraphs": ["Heute gehe ich zum Bürgeramt.", "Ich brauche eine Meldebescheinigung."],
            "glossary": [{"surface": "Meldebescheinigung", "lemma": "Meldebescheinigung", "es": "certificado de empadronamiento", "gender": "f", "plural": "Meldebescheinigungen"}],
            "questions": [{"q": "Wohin geht er?", "options": ["Bürgeramt", "Arzt"], "answer": 0, "explanation": "…"}, {"q": "bad", "options": ["a"], "answer": 5}]}
    ai.set_provider(Fake(json.dumps(data)))
    r = client.post("/api/library/generate", json={"level": "A2", "topic": "Bürgeramt", "words": ["Termin"]}).json()
    t = client.get(f"/api/library/{r['id']}").json()
    assert t["kind"] == "generated" and len(t["paragraphs"]) == 2 and len(t["questions"]) == 1
    w = client.get("/api/lookup", params={"word": "Meldebescheinigung", "text_id": r["id"]}).json()
    assert w["es_context"] == "certificado de empadronamiento" and w["gender"] == "f"
    assert any(x["id"] == r["id"] for x in client.get("/api/library").json()["texts"])
    assert client.delete(f"/api/library/{r['id']}").json()["ok"]


def test_ai_lookup(client):
    ai.set_provider(Fake('{"lemma": "jappen", "pos": "verb", "es_context": "jadeaba", "explanation": "antiguo"}'))
    assert client.post("/api/lookup/ai", json={"word": "jappte", "sentence": "der jappte"}).json()["lemma"] == "jappen"
