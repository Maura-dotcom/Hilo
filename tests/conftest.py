import pytest


@pytest.fixture(autouse=True)
def base_de_datos_temporal(tmp_path, monkeypatch):
    """Cada test usa su propia base de datos SQLite y el modo simulado."""
    monkeypatch.setenv("HILO_DB", str(tmp_path / "hilo.sqlite3"))
    monkeypatch.setenv("HILO_MODO", "simulado")
