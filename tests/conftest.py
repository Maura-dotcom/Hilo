import pytest

from hilo.idioma import en_idioma


@pytest.fixture(autouse=True)
def base_de_datos_temporal(tmp_path, monkeypatch):
    """Each test gets its own SQLite database, simulated mode and English (the default language)."""
    monkeypatch.setenv("HILO_DB", str(tmp_path / "hilo.sqlite3"))
    monkeypatch.setenv("HILO_MODO", "simulado")
    with en_idioma("en"):
        yield
