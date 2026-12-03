"""Languages: English by default, Spanish with the EN / ES switch."""

import json
import re
from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.main import app
from hilo.idioma import (
    COOKIE,
    DIR_CATALOGOS,
    _,
    comillas,
    en_idioma,
    euros,
    fecha_larga,
    miles,
)


def test_ingles_por_defecto():
    html = TestClient(app).get("/decision/llamada_01").text
    assert '<html lang="en">' in html and "Hi, Marta" in html
    assert 'href="?lang=es"' in html and 'aria-current="true">EN' in html


def test_el_selector_cambia_a_espanol_y_lo_recuerda():
    cliente = TestClient(app)
    r = cliente.get("/decision/llamada_01?lang=es")
    assert '<html lang="es">' in r.text and "Hola, Marta" in r.text
    assert r.cookies.get(COOKIE) == "es"
    assert "Hola, Marta" in cliente.get("/decision/llamada_01").text   # the cookie keeps it
    assert "Hi, Marta" in cliente.get("/decision/llamada_01?lang=en").text


@pytest.mark.parametrize("ruta", ["/", "/panel/llamada_01", "/decision/llamada_01"])
def test_cada_pagina_tiene_el_selector(ruta):
    html = TestClient(app).get(ruta).text
    assert 'class="idiomas"' in html and 'href="?lang=es"' in html


def test_idioma_desconocido_vuelve_al_ingles():
    assert '<html lang="en">' in TestClient(app).get("/?lang=fr").text


def test_el_enlace_de_la_familia_conserva_el_invitado():
    html = TestClient(app).get("/decision/llamada_01?invitado=1").text
    assert 'href="?lang=es&amp;invitado=1"' in html


def test_el_contenido_de_la_llamada_se_traduce_y_lo_escrito_por_personas_no():
    assert _("Sí, es justo eso.") == "Yes, that's exactly it."
    assert _("Una pregunta que nadie ha traducido") == "Una pregunta que nadie ha traducido"
    with en_idioma("es"):
        assert _("Yes, that's exactly it.") == "Sí, es justo eso."   # known text works both ways


def test_cifras_fechas_y_comillas_en_cada_idioma():
    assert (miles(37900), euros(37900), comillas("x")) == ("37,900", "€37,900", "“x”")
    assert fecha_larga(date(2026, 12, 10)) == "10 December"
    with en_idioma("es"):
        assert (miles(37900), euros(37900), comillas("x")) == ("37.900", "37.900 €", "«x»")
        assert fecha_larga(date(2026, 12, 10)) == "10 de diciembre"


@pytest.mark.parametrize("idioma", ["es", "en"])
def test_los_catalogos_conservan_los_huecos(idioma):
    """A translation keeps the same {placeholders}, or .format() would fail."""
    catalogo = json.loads((DIR_CATALOGOS / f"{idioma}.json").read_text(encoding="utf-8"))
    for original, traducido in catalogo.items():
        assert traducido.strip(), original
        assert set(re.findall(r"\{(\w+)\}", original)) == set(re.findall(r"\{(\w+)\}", traducido)), original


def test_inicio_cuenta_el_recorrido_en_tres_pasos():
    en = TestClient(app).get("/").text
    assert "From the call to the decision" in en and en.count('class="paso-r"') == 3
    assert "After the call" in en
    es = TestClient(app).get("/?lang=es").text
    assert "De la llamada a la decisión" in es and "Al colgar" in es
