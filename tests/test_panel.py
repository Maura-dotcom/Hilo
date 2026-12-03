"""Expert panel: draft, storage and approval."""

from fastapi.testclient import TestClient

from app.main import app
from hilo import almacen
from hilo.borrador import crear_borrador, finalistas_por_momento
from hilo.modelos import EstadoFicha
from hilo.transcripcion import leer, parsear

cliente = TestClient(app)
APROBACION = {"recomendado": "aurea_brisa_lr", "motivo": "Te encaja.", "dudas_pendientes": ["Cargador", " ", ""]}


def test_parsear_transcripcion():
    lineas = parsear(leer("llamada_01"))
    assert lineas[0].momento == "00:05" and lineas[0].hablante == "Laura"
    assert all(not l.texto.startswith("#") for l in lineas)
    assert len(lineas) > 50


def test_borrador_usa_reglas_y_queda_sin_aprobar():
    ficha = crear_borrador("llamada_02")
    assert ficha.estado == EstadoFicha.BORRADOR
    assert ficha.finalistas == ["aurea_nube", "aurea_brisa_lr"]
    assert ficha.recomendacion.modelo == "aurea_nube"


def test_finalistas_se_reducen_al_avanzar_la_llamada():
    pasos = finalistas_por_momento(crear_borrador("llamada_03").criterios)
    assert len(pasos[0]["finalistas"]) == 3
    assert pasos[-1]["finalistas"] == ["aurea_terra"]


def test_almacen_guarda_y_carga():
    ficha = crear_borrador("llamada_01")
    assert almacen.cargar("llamada_01") is None
    almacen.guardar("llamada_01", ficha)
    assert almacen.cargar("llamada_01") == ficha
    almacen.borrar("llamada_01")
    assert almacen.cargar("llamada_01") is None


def test_datos_del_panel():
    r = cliente.get("/api/panel/llamada_01").json()
    assert r["estado"] == "borrador"
    assert r["lineas"][0]["hablante"] == "Laura"
    assert {c["criterio"] for c in r["criterios"]} >= {"plazas", "autonomia_km"}
    assert r["criterios"][0]["deseo"]


def test_pagina_del_panel():
    r = cliente.get("/panel/llamada_01")
    assert r.status_code == 200 and "Expert panel" in r.text
    assert cliente.get("/panel/llamada_99").status_code == 404


def test_aprobar_envia_la_ficha_al_cliente():
    assert ">Draft<" in cliente.get("/decision/llamada_01").text
    r = cliente.post("/api/fichas/llamada_01/aprobar", json=APROBACION)
    assert r.status_code == 200, r.text
    assert r.json()["estado"] == "enviada"
    guardada = almacen.cargar("llamada_01")
    assert guardada.recomendacion.motivo == "Te encaja."
    assert guardada.dudas_pendientes == ["Cargador"]
    pagina = cliente.get("/decision/llamada_01").text
    assert ">Draft<" not in pagina and "Te encaja." in pagina  # text typed by the expert: as written


def test_no_se_aprueba_dos_veces():
    cliente.post("/api/fichas/llamada_01/aprobar", json=APROBACION)
    assert cliente.post("/api/fichas/llamada_01/aprobar", json=APROBACION).status_code == 409


def test_recomendacion_debe_ser_finalista():
    r = cliente.post("/api/fichas/llamada_01/aprobar", json={**APROBACION, "recomendado": "aurea_nube"})
    assert r.status_code == 422
    assert almacen.cargar("llamada_01") is None


def test_motivo_obligatorio():
    r = cliente.post("/api/fichas/llamada_01/aprobar", json={**APROBACION, "motivo": ""})
    assert r.status_code == 422


def test_reiniciar_la_demo():
    cliente.post("/api/fichas/llamada_01/aprobar", json=APROBACION)
    r = cliente.post("/api/fichas/llamada_01/reiniciar", follow_redirects=False)
    assert r.status_code == 303
    assert almacen.cargar("llamada_01") is None
