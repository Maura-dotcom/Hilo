"""Identidad visual: fotos de coches (generadas con IA) una sola vez por página; las personas, con avatar."""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from hilo.pagina import DIR_FOTOS, fotos_css

cliente = TestClient(app)
FOTOS = {"coche_brisa", "coche_terra", "coche_nube"}  # solo coches: las personas no llevan foto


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
    assert "Foto de un coche de Aurea Motors" in html
    assert "fotos de los coches están generadas con IA" in html and "Sin relación oficial con Onlive.ai" in html


def test_las_personas_llevan_avatar_con_su_papel_y_no_foto():
    html = cliente.get("/").text
    assert 'avatar-persona rol-asesor' in html and 'avatar-persona rol-cliente' in html
    assert "foto-marta" not in html and "foto-laura" not in html
    assert 'Marta <span class="papel cliente">cliente</span>' in html
    assert "con Laura, asesora de Aurea" in html


def test_tu_decision_deja_claro_quien_es_quien():
    html = cliente.get("/decision/llamada_01").text
    assert "Hola, Marta" in html
    assert "con Laura, tu asesora en Aurea Motors" in html
    assert '<span class="papel asesor">Tu asesora</span>' in html
    assert "foto retrato" not in html


def test_panel_rotula_cliente_y_asesora():
    html = cliente.get("/panel/llamada_01").text
    assert 'const ROL = { laura: "asesora", daniel: "asesor" };' in html
    assert "Llamada con ${b.cliente.nombre} (cliente)" in html
