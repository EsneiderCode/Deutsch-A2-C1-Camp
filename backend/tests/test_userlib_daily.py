import io
import zipfile

from deutsch_hub import userlib


def _epub() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("mimetype", "application/epub+zip")
        z.writestr("META-INF/container.xml", '<container><rootfiles><rootfile full-path="OEBPS/content.opf"/></rootfiles></container>')
        z.writestr("OEBPS/content.opf", '<package><metadata><dc:title>Mein Buch</dc:title></metadata><manifest>'
                   '<item id="c1" href="c1.xhtml" media-type="application/xhtml+xml"/><item id="c2" href="c2.xhtml" media-type="application/xhtml+xml"/>'
                   '</manifest><spine><itemref idref="c1"/><itemref idref="c2"/></spine></package>')
        z.writestr("OEBPS/c1.xhtml", "<html><body><h1>Kapitel 1</h1><p>Der Esel geht nach Bremen.</p><p>Er ist alt &amp; müde.</p></body></html>")
        z.writestr("OEBPS/c2.xhtml", "<html><body><h2>Kapitel 2</h2>" + "".join(f"<p>Satz Nummer {i} ist hier.</p>" for i in range(400)) + "</body></html>")
    return buf.getvalue()


def test_txt_paragraphs_join_hard_wraps_and_hyphens():
    t = "Es war ein-\nmal ein Esel,\nder war alt.\n\nZweiter Absatz."
    assert userlib.paragraphs_from_text(t) == ["Es war einmal ein Esel, der war alt.", "Zweiter Absatz."]


def test_split_parts_respects_limit():
    parts = userlib.split_parts([("A", ["wort " * 500] * 5)], limit=1200)
    assert len(parts) >= 3 and all(sum(len(p.split()) for p in x["paragraphs"]) <= 1200 for x in parts)


def test_import_epub_and_read_parts(client):
    r = client.post("/api/library/import", files={"file": ("buch.epub", io.BytesIO(_epub()), "application/epub+zip")}, data={"level": "A2"}).json()
    assert r["title"] == "Mein Buch" and r["parts"] >= 2
    t0 = client.get(f"/api/library/{r['id']}").json()
    assert t0["parts"][0] == "Kapitel 1" and t0["paragraphs"]
    t1 = client.get(f"/api/library/{r['id']}", params={"part": 1}).json()
    assert t1["part"] == 1
    p = client.post("/api/reading/progress", json={"text_id": r["id"], "part": 1, "paragraph": 3}).json()
    assert p["part"] == 1 and p["paragraph"] == 3


def test_import_txt_and_bad_file(client):
    txt = "Kapitel 1\n\nHallo Welt. Das ist ein Test.\n\nKapitel 2\n\nNoch ein Absatz.".encode("cp1252")
    r = client.post("/api/library/import", files={"file": ("x.txt", io.BytesIO(txt), "text/plain")}, data={"title": "Test", "level": "B1"}).json()
    assert r["title"] == "Test"
    bad = client.post("/api/library/import", files={"file": ("x.docx", io.BytesIO(b"x"), "application/octet-stream")}, data={"level": "B1"})
    assert bad.status_code == 400


def test_daily_plan_and_steps(client):
    plan = client.get("/api/daily").json()
    assert plan["drill"]["exercises"] and plan["reading"]["text_id"]
    assert all("answers" not in e and "solutions" not in e for e in plan["drill"]["exercises"])
    client.post("/api/lessons/a2-genus/cards/add-all")
    assert client.get("/api/daily").json()["cards"]["due"] > 0
    client.post("/api/daily/cards", json={})
    client.post("/api/daily/drill", json={})
    rd = plan["reading"]
    client.post("/api/reading/progress", json={"text_id": rd["text_id"], "part": rd["part"], "paragraph": rd["to"], "daily": True})
    final = client.get("/api/daily").json()
    assert final["complete"]
    nxt = final["reading"]
    assert nxt["text_id"] != rd["text_id"] or nxt["from"] == rd["to"]
    h = client.get("/api/history").json()
    assert h["streak"] == 1 and h["totals"]["daily_complete"] == 1


def test_diagnostic_plan_drives_daily_drill(client):
    client.post("/api/diagnostic/a1-a2", json={"answers": {}})
    plan = client.get("/api/daily").json()
    assert plan["drill"]["reason"].startswith("Diagnóstico")
