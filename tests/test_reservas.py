"""“Book a test drive”: the client requests the next step and the expert confirms it."""

from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.main import app
from hilo import reservas
from hilo.borrador import crear_borrador

cliente = TestClient(app)


def _dia(llamada: str) -> str:
    return reservas.dias_disponibles(crear_borrador(llamada))[0].isoformat()


def test_dias_disponibles_empiezan_despues_de_la_llamada_y_sin_domingos():
    ficha = crear_borrador("llamada_01")
    dias = reservas.dias_disponibles(ficha, hoy=date(2026, 1, 1))
    assert len(dias) == 6
    assert all(d > ficha.fecha_llamada and d.weekday() != 6 for d in dias)


def test_reserva_de_prueba_ida_y_vuelta():
    dia = _dia("llamada_01")
    r = cliente.post("/api/solicitud/llamada_01", json={"modelo": "aurea_brisa_lr", "fecha": dia, "hora": "17:00"})
    assert r.status_code == 201
    s = r.json()
    assert s["estado"] == "pendiente" and s["tipo"] == "prueba_conduccion"
    assert s["resumen"].startswith("Aurea Brisa Long Range · ") and s["resumen"].endswith("· 17:00")

    html = cliente.get("/decision/llamada_01").text
    assert "Requested · waiting for Laura" in html

    r = cliente.post("/api/solicitud/llamada_01/confirmar", json={"nota": "Te espero en el concesionario de Chamartín."})
    assert r.json()["estado"] == "confirmada"
    html = cliente.get("/decision/llamada_01").text
    assert "✓ Confirmed by Laura" in html and "Chamartín" in html


def test_cambiar_la_reserva_la_deja_pendiente_otra_vez():
    dia = _dia("llamada_01")
    cliente.post("/api/solicitud/llamada_01", json={"modelo": "aurea_terra", "fecha": dia, "hora": "10:00"})
    cliente.post("/api/solicitud/llamada_01/confirmar", json={})
    s = cliente.post("/api/solicitud/llamada_01", json={"modelo": "aurea_terra", "fecha": dia, "hora": "18:30"}).json()
    assert s["estado"] == "pendiente" and s["hora"] == "18:30" and s["nota_experto"] is None


@pytest.mark.parametrize("datos", [
    {"modelo": "aurea_nube", "hora": "17:00"},                     # not one of Marta's finalists
    {"modelo": "aurea_brisa_lr", "fecha": "2020-01-01", "hora": "17:00"},
    {"modelo": "aurea_brisa_lr", "hora": "03:00"},
])
def test_solicitudes_no_validas(datos):
    datos.setdefault("fecha", _dia("llamada_01"))
    assert cliente.post("/api/solicitud/llamada_01", json=datos).status_code == 422


def test_presupuesto_solo_pide_modelo():
    r = cliente.post("/api/solicitud/llamada_03", json={"modelo": "aurea_terra", "fecha": "x", "hora": "y"})
    assert r.status_code == 201
    s = r.json()
    assert s["tipo"] == "presupuesto" and s["fecha"] is None and s["resumen"] == "Aurea Terra PHEV"


def test_confirmar_sin_solicitud_da_404_y_repetir_la_demo_la_borra():
    assert cliente.post("/api/solicitud/llamada_02/confirmar", json={}).status_code == 404
    cliente.post("/api/solicitud/llamada_02", json={"modelo": crear_borrador("llamada_02").finalistas[0],
                                                   "fecha": _dia("llamada_02"), "hora": "11:30"})
    cliente.post("/api/fichas/llamada_02/reiniciar", follow_redirects=False)
    assert cliente.get("/api/solicitud/llamada_02").json() is None


def test_la_pagina_tiene_el_boton_activo_y_el_formulario():
    html = cliente.get("/decision/llamada_01").text
    assert 'class="boton  js-reservar">Book a test drive' in html
    assert 'id="dialogo-reserva"' in html and 'name="fecha"' in html and 'name="modelo"' in html
    html3 = cliente.get("/decision/llamada_03").text
    assert 'name="modelo"' in html3 and 'name="fecha"' not in html3
