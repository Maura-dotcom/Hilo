"""Finalists and comparison table: rules, no language model."""

import html as html_lib
import re

import pytest

from hilo.catalogo import cargar_catalogo
from hilo.comparativa import (
    describir_deseo,
    elegir_finalistas,
    evaluar,
    tabla_comparativa,
)
from hilo.idioma import en_idioma
from hilo.modelos import Criterio
from hilo.pagina import cargar_ficha, generar_html

CATALOGO = cargar_catalogo()
LLAMADAS = ["llamada_01", "llamada_02", "llamada_03"]


def crit(criterio, valor, importancia="alta"):
    return Criterio(criterio=criterio, valor=valor, importancia=importancia, momento="00:01")


@pytest.mark.parametrize("llamada", LLAMADAS)
def test_finalistas_coinciden_con_el_experto(llamada):
    """The rules propose the same finalists the expert picked by hand."""
    ficha = cargar_ficha(llamada)
    assert elegir_finalistas(ficha.criterios, CATALOGO) == ficha.finalistas


def test_un_criterio_alto_que_no_se_cumple_descarta():
    finalistas = elegir_finalistas([crit("plazas", 7)], CATALOGO)
    assert finalistas == ["aurea_terra"]


def test_el_presupuesto_se_puede_estirar_pero_las_plazas_no():
    # Only the Nube fits €30,000; the Brisa only fails on price and stays as the alternative.
    finalistas = elegir_finalistas([crit("presupuesto_eur", "<= 30000"), crit("plazas", 4)], CATALOGO)
    assert finalistas == ["aurea_nube", "aurea_brisa_lr"]


def test_sin_criterios_comprobables_no_se_descarta_nada():
    finalistas = elegir_finalistas([crit("maletero", "grande")], CATALOGO)
    assert len(finalistas) == 3


@pytest.mark.parametrize(
    ("criterio", "valor", "modelo", "esperado"),
    [
        ("autonomia_km", ">= 400", "aurea_brisa_lr", True),
        ("autonomia_km", ">= 400", "aurea_nube", False),
        ("presupuesto_eur", "<= 38000", "aurea_terra", False),
        ("presupuesto_eur", 38000, "aurea_brisa_lr", True),
        ("etiqueta_dgt", "0", "aurea_terra", True),
        ("etiqueta_dgt", "ECO", "aurea_terra", False),
        ("maletero", "grande", "aurea_terra", None),
        ("inventado", "x", "aurea_terra", None),
    ],
)
def test_evaluar(criterio, valor, modelo, esperado):
    assert evaluar(CATALOGO[modelo], crit(criterio, valor)) is esperado


def test_describir_deseo():
    assert describir_deseo(crit("presupuesto_eur", "<= 38000")) == "up to €38,000"
    assert describir_deseo(crit("autonomia_km", ">= 400")) == "at least 400 km"
    assert describir_deseo(crit("plazas", 5)) == "5 seats"
    assert describir_deseo(crit("carga", "garaje comunitario")) == "garaje comunitario"  # unknown text: as said


def test_describir_deseo_en_espanol():
    with en_idioma("es"):
        assert describir_deseo(crit("presupuesto_eur", "<= 38000")) == "hasta 38.000 €"
        assert describir_deseo(crit("autonomia_km", ">= 400")) == "al menos 400 km"
        assert describir_deseo(crit("plazas", 5)) == "5 plazas"


def test_criterios_sin_regla_no_generan_fila():
    filas = tabla_comparativa([crit("color_favorito", "rojo"), crit("plazas", 5)], ["aurea_terra"], CATALOGO)
    assert [f.criterio for f in filas] == ["plazas"]


# --- Zero made-up figures -------------------------------------------------


def _numeros(texto):
    """Numbers as English writes them: 37,900 and 7.9."""
    return {float(n.replace(",", "")) for n in re.findall(r"\d+(?:[.,]\d+)*", texto)}


def _numeros_de_ficha(modelo):
    numeros = set()
    for valor in modelo.model_dump().values():
        if isinstance(valor, (int, float)) and not isinstance(valor, bool):
            numeros.add(float(valor))
        elif isinstance(valor, str):
            numeros |= _numeros(valor)
    return numeros


@pytest.mark.parametrize("llamada", LLAMADAS)
def test_cero_cifras_inventadas_en_la_tabla(llamada):
    """Every figure in the table is on that model's official sheet."""
    ficha = cargar_ficha(llamada)
    for fila in tabla_comparativa(ficha.criterios, ficha.finalistas, CATALOGO):
        for modelo, texto in fila.valores.items():
            inventadas = _numeros(texto) - _numeros_de_ficha(CATALOGO[modelo])
            assert not inventadas, f"{fila.etiqueta} de {modelo}: {inventadas}"


@pytest.mark.parametrize("llamada", LLAMADAS)
def test_cero_cifras_inventadas_en_la_pagina(llamada):
    """The page cells only hold figures from the finalists' sheets."""
    ficha = cargar_ficha(llamada)
    html = generar_html(ficha, CATALOGO)
    tbody = html.split("<tbody>")[1].split("</tbody>")[0]
    celdas = re.findall(r"<td[^>]*>(.*?)</td>", tbody, re.S)
    assert len(celdas) == len(ficha.finalistas) * len(tabla_comparativa(ficha.criterios, ficha.finalistas, CATALOGO))
    permitidas = set().union(*(_numeros_de_ficha(CATALOGO[m]) for m in ficha.finalistas))
    assert _numeros(html_lib.unescape(" ".join(celdas))) - permitidas == set()  # &#39; is not a figure


@pytest.mark.parametrize("llamada", LLAMADAS)
def test_cero_cifras_inventadas_en_la_recomendacion(llamada):
    """The highlighted figures of the recommended car come from its sheet."""
    ficha = cargar_ficha(llamada)
    html = generar_html(ficha, CATALOGO)
    datos = html.split('<div class="datos num">')[1].split("</div>\n      </div>")[0]
    valores = re.findall(r'<div class="valor">(.*?)</div>', datos)
    assert len(valores) == 4
    assert _numeros(" ".join(valores)) <= _numeros_de_ficha(CATALOGO[ficha.recomendacion.modelo])


def test_pagina_muestra_lo_esencial():
    html = generar_html(cargar_ficha("llamada_01"), CATALOGO)
    for texto in ("Hi, Marta", "Aurea Brisa Long Range", "★ Recommended", "Laura&#39;s recommendation",
                  "Open questions", "Book a test drive", "Share with the family", "Draft", "4 of 4"):
        assert texto in html


def test_pagina_escapa_el_html():
    ficha = cargar_ficha("llamada_01").model_copy(update={"dudas_pendientes": ["<script>x</script>"]})
    assert "<script>x</script>" not in generar_html(ficha, CATALOGO)
