"""The "Your decision" page as a product: summary, the client's words, the expert's quotes, "What if…?" and the assistant."""

from fastapi.testclient import TestClient

from app.main import app
from hilo.catalogo import cargar_catalogo
from hilo.escenarios import propuestas, simular
from hilo.idioma import _
from hilo.pagina import cargar_ficha
from hilo.transcripcion import leer, parsear

cliente = TestClient(app)
CATALOGO = cargar_catalogo()


def test_resumen_y_palabras_del_cliente():
    html = cliente.get("/decision/llamada_01").text
    assert "In short" in html and "it meets 4 of the 4 things you asked for" in html
    assert "What you told us" in html
    assert "four hundred kilometres of range" in html          # their own words, translated
    assert "The Brisa meets it" in html


def test_resumen_en_espanol_con_sus_palabras_literales():
    html = TestClient(app).get("/decision/llamada_01?lang=es").text
    assert "En resumen" in html and "Lo que nos contaste" in html
    assert "cuatrocientos kilómetros de autonomía" in html          # literal, as said on the call
    assert "El Brisa lo cumple" in html


def test_citas_literales_del_experto_en_los_momentos_clave():
    html = cliente.get("/decision/llamada_01").text
    linea = next(l for l in parsear(leer("llamada_01")) if l.momento == "05:40")
    assert linea.hablante == "Laura" and _(linea.texto)[:60] in html
    assert "What they told you on the call" in html


def test_tarjetas_de_finalistas_con_lo_que_cumple_y_lo_que_no():
    html = cliente.get("/decision/llamada_01").text
    assert html.count('<article class="finalista') == 2 and "Laura&#39;s pick" in html
    assert 'class="contra"><span class="icono-no">✕</span>Budget' in html   # the Terra is over budget


def test_y_si_por_la_api_no_cambia_la_ficha():
    antes = cliente.get("/decision/llamada_01").text.count('<article class="finalista')
    r = cliente.post("/api/y_si/llamada_01", json={"criterio": "plazas", "valor": ">= 7"}).json()
    assert r["finalistas_despues"] == ["Aurea Terra PHEV"] and r["recomendacion_sigue"] is False
    assert cliente.get("/decision/llamada_01").text.count('<article class="finalista') == antes
    assert cliente.post("/api/y_si/llamada_01", json={"criterio": "color", "valor": "rojo"}).status_code == 422


def test_propuestas_con_sentido_para_cada_cliente():
    p1 = [p["criterio"] for p in propuestas(cargar_ficha("llamada_01"))]
    assert p1 == ["plazas", "presupuesto_eur", "autonomia_km"]
    p3 = propuestas(cargar_ficha("llamada_03"))
    assert p3[0]["pregunta"] == "What if five seats were enough?"
    r = simular(cargar_ficha("llamada_03"), CATALOGO, "plazas", ">= 5")
    assert len(r["finalistas_despues"]) >= 2


def test_ficha_para_el_asistente_de_ia():
    html = cliente.get("/decision/llamada_01").text
    assert 'id="copiar-asistente"' in html
    assert "Aurea Brisa Long Range (€37,900, 5 seats, 460 km WLTP, 470 l boot)" in html
