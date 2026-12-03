"""Visual identity: car photos (AI-generated) once per page; people get an avatar."""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from hilo.pagina import DIR_FOTOS, fotos_css

cliente = TestClient(app)
FOTOS = {"coche_brisa", "coche_terra", "coche_nube"}  # cars only: people have no photo


def test_estan_todas_las_fotos_y_pesan_poco():
    assert {f.stem for f in DIR_FOTOS.glob("*.jpg")} == FOTOS
    assert all(f.stat().st_size < 120_000 for f in DIR_FOTOS.glob("*.jpg"))
    css = str(fotos_css())
    assert all(f".foto-{n}{{background-image:url(data:image/jpeg;base64," in css for n in FOTOS)


@pytest.mark.parametrize("ruta", ["/", "/panel/llamada_01", "/decision/llamada_01"])
def test_cada_pagina_lleva_las_fotos_una_vez(ruta):
    html = cliente.get(ruta).text
    assert html.count(".foto-coche_brisa{background-image") == 1
    assert 'class="foto foto-coche foto-coche_' in html


def test_inicio_muestra_coches_y_clientes_con_texto_alternativo():
    html = cliente.get("/").text
    for nombre in ("Marta", "Javier", "Rubén", "Laura"):
        assert f'role="img" aria-label="{nombre}"' in html
    assert "Photo of an Aurea Motors car" in html
    assert "car photos are AI-generated" in html and "No official relationship with Onlive.ai" in html


def test_las_personas_llevan_avatar_con_su_papel_y_no_foto():
    html = cliente.get("/").text
    assert 'avatar-persona rol-asesor' in html and 'avatar-persona rol-cliente' in html
    assert "foto-marta" not in html and "foto-laura" not in html
    assert 'Marta <span class="papel cliente">client</span>' in html
    assert "with Laura, Aurea advisor" in html


def test_tu_decision_deja_claro_quien_es_quien():
    html = cliente.get("/decision/llamada_01").text
    assert "Hi, Marta" in html
    assert "with Laura, your Aurea Motors advisor" in html
    assert '<span class="papel asesor">Your advisor</span>' in html
    assert "foto retrato" not in html


def test_panel_rotula_cliente_y_asesora():
    html = cliente.get("/panel/llamada_01").text
    assert 'IDIOMA === "en" ? { laura: "advisor", daniel: "advisor" } : { laura: "asesora", daniel: "asesor" }' in html
    assert '"Call with {cliente} (client)"' in html
    es = TestClient(app).get("/panel/llamada_01?lang=es").text
    assert '"Llamada con {cliente} (cliente)"' in es and 'const T = ' in es
