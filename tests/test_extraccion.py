"""Criteria extraction with a fake model (without calling the API)."""

from types import SimpleNamespace

import pytest

from hilo.evaluacion import DIR_TRANSCRIPCIONES, comparar, esperados_de
from hilo.extraccion import (
    CriterioExtraido,
    CriteriosExtraidos,
    extraer_criterios,
    momentos_de,
)
from hilo.llm import ErrorLLM

TRANSCRIPCION = """[00:57] Marta: Unos sesenta kilómetros al día.
[01:35] Marta: Somos cinco.
[03:12] Marta: Necesito por lo menos cuatrocientos kilómetros de autonomía.
"""


def ext(criterio, valor, momento, importancia="alta"):
    return CriterioExtraido(criterio=criterio, valor=valor, importancia=importancia, momento=momento, cita="…")


class ModeloFalso:
    """Imita client.beta.messages.parse y devuelve respuestas preparadas."""

    def __init__(self, *respuestas, stop_reason="end_turn"):
        self.respuestas = list(respuestas)
        self.stop_reason = stop_reason
        self.llamadas = []
        self.beta = SimpleNamespace(messages=SimpleNamespace(parse=self._parse))

    def _parse(self, **kwargs):
        self.llamadas.append(kwargs)
        return SimpleNamespace(stop_reason=self.stop_reason, parsed_output=self.respuestas.pop(0))


BUENA = CriteriosExtraidos(
    criterios=[
        ext("plazas", "5", "01:35"),
        ext("autonomia_km", ">= 400", "03:12"),
        ext("km_diarios", "60", "00:57", "baja"),
    ]
)


def test_extrae_y_convierte_numeros():
    modelo = ModeloFalso(BUENA)
    criterios = extraer_criterios(TRANSCRIPCION, cliente=modelo, modelo="claude-opus-5-5")
    assert [c.criterio for c in criterios] == ["plazas", "autonomia_km", "km_diarios"]
    assert criterios[0].valor == 5
    assert criterios[1].valor == ">= 400"
    assert len(modelo.llamadas) == 1


def test_envia_la_transcripcion_y_el_formato():
    modelo = ModeloFalso(BUENA)
    extraer_criterios(TRANSCRIPCION, cliente=modelo, modelo="claude-opus-5-5")
    llamada = modelo.llamadas[0]
    assert TRANSCRIPCION in llamada["messages"][0]["content"]
    assert llamada["output_format"] is CriteriosExtraidos
    assert llamada["fallbacks"] == "default"


def test_modelo_sin_fallback_no_lo_pide():
    modelo = ModeloFalso(BUENA)
    extraer_criterios(TRANSCRIPCION, cliente=modelo, modelo="claude-haiku-5-5")
    assert "fallbacks" not in modelo.llamadas[0]


def test_reintenta_si_el_momento_no_existe():
    mala = CriteriosExtraidos(criterios=[ext("plazas", "5", "09:99"), ext("plazas", "5", "07:00")])
    modelo = ModeloFalso(mala, BUENA)
    criterios = extraer_criterios(TRANSCRIPCION, cliente=modelo, modelo="claude-opus-5-5")
    assert len(criterios) == 3
    assert len(modelo.llamadas) == 2
    segundo = modelo.llamadas[1]["messages"][0]["content"]
    assert "07:00 does not exist" in segundo


def test_falla_tras_dos_intentos_malos():
    mala = CriteriosExtraidos(criterios=[ext("plazas", "5", "07:00")])
    modelo = ModeloFalso(mala, mala)
    with pytest.raises(ErrorLLM, match="after retrying"):
        extraer_criterios(TRANSCRIPCION, cliente=modelo, modelo="claude-opus-5-5")


def test_criterios_repetidos_cuentan_como_error():
    repetida = CriteriosExtraidos(criterios=[ext("plazas", "5", "01:35"), ext("plazas", "4", "01:35")])
    modelo = ModeloFalso(repetida, BUENA)
    extraer_criterios(TRANSCRIPCION, cliente=modelo, modelo="claude-opus-5-5")
    assert "repeated" in modelo.llamadas[1]["messages"][0]["content"]


def test_rechazo_del_modelo():
    modelo = ModeloFalso(BUENA, stop_reason="refusal")
    with pytest.raises(ErrorLLM, match="refused"):
        extraer_criterios(TRANSCRIPCION, cliente=modelo, modelo="claude-opus-5-5")


def test_momentos_de_transcripcion_real():
    texto = (DIR_TRANSCRIPCIONES / "llamada_01.txt").read_text(encoding="utf-8")
    assert {"00:05", "03:12", "12:18"} <= momentos_de(texto)


def test_comparar_con_la_ficha_esperada():
    esperados = esperados_de("llamada_01")
    criterios = extraer_criterios(TRANSCRIPCION, cliente=ModeloFalso(BUENA), modelo="claude-opus-5-5")
    r = comparar("llamada_01", criterios, esperados)
    assert set(r.aciertos) == {"plazas", "autonomia_km", "km_diarios"}
    assert "presupuesto_eur" in r.faltan
    assert r.cobertura == pytest.approx(3 / len(esperados))
