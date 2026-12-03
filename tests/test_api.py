from fastapi.testclient import TestClient

from app.main import app

cliente = TestClient(app)


def test_hola():
    r = cliente.get("/")
    assert r.status_code == 200
    assert r.json() == {"mensaje": "Hola, soy Hilo"}


def test_lista_y_detalle_de_modelos():
    assert len(cliente.get("/modelos").json()) == 3
    brisa = cliente.get("/modelos/aurea_brisa_lr").json()
    assert brisa["plazas"] == 5


def test_modelo_inexistente_da_404():
    assert cliente.get("/modelos/aurea_cohete").status_code == 404
