import pytest

from deutsch_hub import config, db


@pytest.fixture(autouse=True)
def temp_db(tmp_path, monkeypatch):
    from deutsch_hub import dictionary, reader

    monkeypatch.setattr(config, "CACHE_DIR", tmp_path / "cache")
    # Tests use only the committed starter dictionary, never the big local build.
    monkeypatch.setattr(config, "DICT_PATH", tmp_path / "no-dictionary.db")
    dictionary.get_dictionary.cache_clear()
    reader._fixed_cache.clear()
    conn = db.connect(tmp_path / "test.db")
    db.set_conn(conn)
    yield conn
    db.set_conn(None)
    conn.close()


@pytest.fixture()
def client():
    from fastapi.testclient import TestClient

    from deutsch_hub.main import app

    return TestClient(app)
