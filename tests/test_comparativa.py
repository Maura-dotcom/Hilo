"""Finalistas y tabla comparativa: reglas, sin modelo de lenguaje."""

import re

import pytest

from hilo.catalogo import cargar_catalogo
from hilo.comparativa import describir_deseo, elegir_finalistas, evaluar, tabla_comparativa
from hilo.modelos import Criterio
from hilo.pagina import cargar_ficha, generar_html

CATALOGO = cargar_catalogo()
LLAMADAS = ["llamada_01", "llamada_02", "llamada_03"]


def crit(criterio, valor, importancia="alta"):
    return Criterio(criterio=criterio, valor=valor, importancia=importancia, momento="00:01")


@pytest.mark.parametrize("llamada", LLAMADAS)
def test_finalistas_coinciden_con_el_experto(llamada):
    """Las reglas proponen los mismos finalistas que eligió el experto a mano."""
    ficha = cargar_ficha(llamada)
    assert elegir_finalistas(ficha.criterios, CATALOGO) == ficha.finalistas


def test_un_criterio_alto_que_no_se_cumple_descarta():
    finalistas = elegir_finalistas([crit("plazas", 7)], CATALOGO)
    assert finalistas == ["aurea_terra"]


def test_el_presupuesto_se_puede_estirar_pero_las_plazas_no():
    # Solo el Nube entra en 30.000 €; el Brisa solo falla en precio y queda de alternativa.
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
    assert describir_deseo(crit("presupuesto_eur", "<= 38000")) == "hasta 38.000 €"
    assert describir_deseo(crit("autonomia_km", ">= 400")) == "al menos 400 km"
    assert describir_deseo(crit("plazas", 5)) == "5 plazas"
    assert describir_deseo(crit("carga", "garaje comunitario")) == "garaje comunitario"


def test_criterios_sin_regla_no_generan_fila():
    filas = tabla_comparativa([crit("color_favorito", "rojo"), crit("plazas", 5)], ["aurea_terra"], CATALOGO)
    assert [f.criterio for f in filas] == ["plazas"]


# --- Cero cifras inventadas ------------------------------------------------


def _numeros(texto):
    return {float(n.replace(".", "").replace(",", ".")) for n in re.findall(r"\d+(?:[.,]\d+)*", texto)}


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
    """Cada cifra de la tabla está en la ficha oficial de ese modelo."""
    ficha = cargar_ficha(llamada)
    for fila in tabla_comparativa(ficha.criterios, ficha.finalistas, CATALOGO):
        for modelo, texto in fila.valores.items():
            inventadas = _numeros(texto) - _numeros_de_ficha(CATALOGO[modelo])
            assert not inventadas, f"{fila.etiqueta} de {modelo}: {inventadas}"


@pytest.mark.parametrize("llamada", LLAMADAS)
def test_cero_cifras_inventadas_en_la_pagina(llamada):
    """En las celdas de la página solo hay cifras de las fichas de los finalistas."""
    ficha = cargar_ficha(llamada)
    html = generar_html(ficha, CATALOGO)
    tbody = html.split("<tbody>")[1].split("</tbody>")[0]
    celdas = re.findall(r"<td[^>]*>(.*?)</td>", tbody, re.S)
    assert len(celdas) == len(ficha.finalistas) * len(tabla_comparativa(ficha.criterios, ficha.finalistas, CATALOGO))
    permitidas = set().union(*(_numeros_de_ficha(CATALOGO[m]) for m in ficha.finalistas))
    assert _numeros(" ".join(celdas)) - permitidas == set()


@pytest.mark.parametrize("llamada", LLAMADAS)
def test_cero_cifras_inventadas_en_la_recomendacion(llamada):
    """Los datos destacados del coche recomendado salen de su ficha."""
    ficha = cargar_ficha(llamada)
    html = generar_html(ficha, CATALOGO)
    datos = html.split('<div class="datos num">')[1].split("</div>\n      </div>")[0]
    valores = re.findall(r'<div class="valor">(.*?)</div>', datos)
    assert len(valores) == 4
    assert _numeros(" ".join(valores)) <= _numeros_de_ficha(CATALOGO[ficha.recomendacion.modelo])


def test_pagina_muestra_lo_esencial():
    html = generar_html(cargar_ficha("llamada_01"), CATALOGO)
    for texto in ("Hola, Marta", "Aurea Brisa Long Range", "★ Recomendado", "La recomendación de Laura",
                  "Dudas pendientes", "Reservar prueba", "Compartir con la familia", "Borrador", "4 de 4"):
        assert texto in html


def test_pagina_escapa_el_html():
    ficha = cargar_ficha("llamada_01").model_copy(update={"dudas_pendientes": ["<script>x</script>"]})
    assert "<script>x</script>" not in generar_html(ficha, CATALOGO)
