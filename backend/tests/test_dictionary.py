import json

from deutsch_hub.dictionary import Dictionary, build, parse_entry

NOUN = {"word": "Mühle", "pos": "noun", "lang_code": "de", "tags": ["feminine"],
        "forms": [{"form": "Mühle", "tags": ["nominative", "singular"], "article": "die"},
                  {"form": "Mühlen", "tags": ["nominative", "plural"], "article": "die"}],
        "translations": [{"word": "molino", "lang_code": "es"}, {"word": "mill", "lang_code": "en"}],
        "senses": [{"glosses": ["Anlage zum Mahlen"], "examples": [{"text": "Der Esel trägt Säcke zur Mühle."}]}]}
VERB = {"word": "aufstehen", "pos": "verb", "lang_code": "de",
        "forms": [{"form": "stand auf", "tags": ["past"]}, {"form": "aufgestanden", "tags": ["participle-2", "perfect"]},
                  {"form": "sein", "tags": ["auxiliary", "perfect"]}],
        "translations": [{"word": "levantarse", "lang_code": "es"}],
        "senses": [{"glosses": ["sich erheben"]}]}


def test_parse_noun_and_verb():
    n = parse_entry(NOUN)
    assert n["gender"] == "f" and n["plural"] == "Mühlen" and json.loads(n["es"]) == ["molino"]
    v = parse_entry(VERB)
    assert v["praeteritum"] == "stand auf" and v["partizip2"] == "aufgestanden" and v["auxiliary"] == "sein"


def test_build_and_lookup(tmp_path):
    db = tmp_path / "d.db"
    assert build([NOUN, VERB, {"word": "x", "pos": "noun", "lang_code": "en"}], db) == 2
    d = Dictionary(db, starter=tmp_path / "none.jsonl")
    assert d.source == "full"
    assert d.lookup("mühle")[0]["es"] == ["molino"]


def test_form_index_fixes_bad_lemma(tmp_path):
    from deutsch_hub.reader import fix_lemmas

    sack = {"word": "Sack", "pos": "noun", "lang_code": "de", "tags": ["masculine"],
            "forms": [{"form": "Säcke", "tags": ["nominative", "plural"]}],
            "translations": [{"word": "saco", "lang_code": "es"}], "senses": [{"glosses": ["Behälter"]}]}
    db = tmp_path / "d.db"
    build([sack], db)
    d = Dictionary(db, starter=tmp_path / "none.jsonl")
    assert d.lemmas_for_form("Säcke") == [("Sack", "noun")]
    ann = [[[{"t": "Säcke", "ws": "", "w": 1, "l": "Säck", "p": "NOUN"}]]]
    assert fix_lemmas(ann, d)[0][0][0]["l"] == "Sack"
