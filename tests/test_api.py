from fastapi.testclient import TestClient

from app.main import app

cliente = TestClient(app)


def test_inicio_enlaza_las_llamadas():
    r = cliente.get("/")
    assert r.status_code == 200
    assert "/panel/llamada_01" in r.text and "/decision/llamada_03" in r.text


def test_lista_y_detalle_de_modelos():
    assert len(cliente.get("/modelos").json()) == 3
    brisa = cliente.get("/modelos/aurea_brisa_lr").json()
    assert brisa["plazas"] == 5


def test_modelo_inexistente_da_404():
    assert cliente.get("/modelos/aurea_cohete").status_code == 404


def test_pagina_tu_decision():
    r = cliente.get("/decision/llamada_01")
    assert r.status_code == 200
    assert "Tu decisión, Marta" in r.text


def test_pagina_tu_decision_inexistente():
    assert cliente.get("/decision/llamada_99").status_code == 404
