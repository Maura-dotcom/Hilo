"""“Ask Laura”: instant answers from the record, and the expert's answer."""

import re

from fastapi.testclient import TestClient

from app.main import app
from hilo.borrador import crear_borrador
from hilo.catalogo import cargar_catalogo
from hilo.idioma import _, en_idioma
from hilo.preguntas import responder_desde_ficha

cliente = TestClient(app)
catalogo = cargar_catalogo()


def test_contesta_con_las_cifras_de_los_finalistas():
    ficha = crear_borrador("llamada_01")
    for pregunta in ("Will the pushchair fit in the boot?", "¿Cabe el carrito en el maletero?"):
        r = responder_desde_ficha(pregunta, ficha, catalogo)
        for mid in ficha.finalistas:
            m = catalogo[mid]
            assert f"{m.nombre}: {m.maletero_litros} l boot" in r
    with en_idioma("es"):
        r = responder_desde_ficha("¿Cabe el carrito en el maletero?", ficha, catalogo)
        assert f"{catalogo[ficha.finalistas[0]].nombre}: {catalogo[ficha.finalistas[0]].maletero_litros} l de maletero" in r


def test_cero_cifras_inventadas():
    ficha = crear_borrador("llamada_02")
    r = responder_desde_ficha("How much is it, what range does it have and how long does it take to charge?", ficha, catalogo)
    permitidas = set()
    for mid in ficha.finalistas:
        for v in catalogo[mid].model_dump().values():
            if isinstance(v, float) and v.is_integer():
                v = int(v)
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                permitidas.add(f"{v:,}" if isinstance(v, int) else str(v))
    permitidas |= {"10", "80"}  # "from 10 to 80%"
    for cifra in re.findall(r"\d[\d.,]*\d|\d", r):
        assert cifra in permitidas, cifra


def test_el_por_que_es_el_del_experto():
    ficha = crear_borrador("llamada_01")
    r = responder_desde_ficha("Why did you recommend that one?", ficha, catalogo)
    assert _(ficha.recomendacion.motivo) in r and r.startswith("Laura")


def test_sin_datos_no_contesta():
    assert responder_desde_ficha("¿Qué tal el seguro?", crear_borrador("llamada_01"), catalogo) is None


def test_ida_y_vuelta_cliente_experto():
    r = cliente.post("/api/preguntas/llamada_01", json={"texto": "¿Qué tal el seguro?"})
    assert r.status_code == 201
    p = r.json()
    assert p["respuesta_hilo"] is None and p["respuesta_experto"] is None

    r = cliente.post(f"/api/preguntas/llamada_01/{p['id']}/responder", json={"texto": "Te paso tres presupuestos mañana."})
    assert r.json()["respuesta_experto"] == "Te paso tres presupuestos mañana."

    lista = cliente.get("/api/preguntas/llamada_01").json()
    assert [x["texto"] for x in lista] == ["¿Qué tal el seguro?"]
    assert cliente.get("/api/preguntas/llamada_02").json() == []


def test_la_pagina_trae_el_formulario_y_las_preguntas():
    cliente.post("/api/preguntas/llamada_01", json={"texto": "¿Cuánto cuesta?"})
    html = cliente.get("/decision/llamada_01").text
    assert 'id="form-pregunta"' in html and "Ask Laura" in html
    assert "cuesta?" in html  # the conversation's initial data (JSON)
    assert "disabled" not in html.split('id="enviar-pregunta"')[1][:40]


def test_errores():
    assert cliente.post("/api/preguntas/llamada_01", json={"texto": "   "}).status_code == 422
    assert cliente.post("/api/preguntas/llamada_99", json={"texto": "hola"}).status_code == 404
    assert cliente.post("/api/preguntas/llamada_01/999/responder", json={"texto": "x"}).status_code == 404


def test_repetir_la_demo_borra_las_preguntas():
    cliente.post("/api/preguntas/llamada_01", json={"texto": "¿Cuánto cuesta?"})
    cliente.post("/api/fichas/llamada_01/reiniciar", follow_redirects=False)
    assert cliente.get("/api/preguntas/llamada_01").json() == []
