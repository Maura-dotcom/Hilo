"""Identidad visual: fotos (generadas con IA, ficticias) incrustadas una sola vez por página."""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from hilo.pagina import DIR_FOTOS, fotos_css

cliente = TestClient(app)
FOTOS = {"coche_brisa", "coche_terra", "coche_nube", "laura", "marta", "javier", "ruben", "daniel"}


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
    assert "fotos generadas con IA" in html and "Sin relación oficial con Onlive.ai" in html
