from deutsch_hub import nlp


def _words(par):
    return [t for s in par for t in s if t.get("w")]


def test_separable_verb_is_detected():
    toks = _words(nlp.annotate_paragraph("Ich stehe jeden Tag um sechs Uhr auf."))
    stehe = next(t for t in toks if t["t"] == "stehe")
    auf = next(t for t in toks if t["t"] == "auf")
    assert stehe["s"] == "aufstehen" and auf["s"] == "aufstehen"


def test_lemma_and_gender():
    toks = _words(nlp.annotate_paragraph("Der Esel trug die Säcke zur Mühle."))
    esel = next(t for t in toks if t["t"] == "Esel")
    saecke = next(t for t in toks if t["t"] == "Säcke")
    assert esel["g"] == "m" and esel["l"] == "Esel" and saecke["p"] == "NOUN"


def test_text_roundtrip_keeps_whitespace_and_newlines(tmp_path):
    paras = ["Erste Zeile,\nzweite Zeile."]
    ann = nlp.annotate_text(paras, "t", cache_dir=tmp_path)
    rebuilt = "".join(t["t"] + t["ws"] for s in ann[0] for t in s)
    assert rebuilt.strip() == paras[0]
    assert list(tmp_path.iterdir())  # cached
