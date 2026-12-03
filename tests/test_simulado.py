import pytest

from hilo.evaluacion import DIR_TRANSCRIPCIONES, comparar, esperados_de
from hilo.extraccion import extraer_criterios
from hilo.llm import ErrorLLM, crear_cliente
from hilo.simulado import ClienteSimulado


@pytest.mark.parametrize("llamada", ["llamada_01", "llamada_02", "llamada_03"])
def test_modo_simulado_extrae_sin_api(llamada):
    texto = (DIR_TRANSCRIPCIONES / f"{llamada}.txt").read_text(encoding="utf-8")
    criterios = extraer_criterios(texto, cliente=ClienteSimulado(), modelo="claude-opus-5-5")
    r = comparar(llamada, criterios, esperados_de(llamada))
    assert r.cobertura == 1.0 and not r.sobran


def test_modo_simulado_no_acepta_otras_llamadas():
    with pytest.raises(ErrorLLM, match="simulated mode"):
        extraer_criterios("[00:01] A: hola", cliente=ClienteSimulado(), modelo="claude-opus-5-5")


def test_simulado_es_el_modo_por_defecto(monkeypatch):
    monkeypatch.delenv("HILO_MODO", raising=False)
    assert isinstance(crear_cliente(), ClienteSimulado)


def test_modo_invalido(monkeypatch):
    monkeypatch.setenv("HILO_MODO", "gratis")
    with pytest.raises(ValueError, match="HILO_MODO"):
        crear_cliente()
