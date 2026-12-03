"""The MCP connector, tested in memory with the official SDK client (no API)."""

import asyncio
import re

import pytest
from mcp import Client

from conector_mcp.servidor import servidor
from hilo import almacen
from hilo.borrador import crear_borrador
from hilo.catalogo import cargar_catalogo

catalogo = cargar_catalogo()


def llamar(herramienta: str, argumentos: dict | None = None):
    async def _():
        async with Client(servidor) as cliente:
            return await cliente.call_tool(herramienta, argumentos or {})

    return asyncio.run(_())


def aprobar(llamada: str) -> None:
    almacen.guardar(llamada, crear_borrador(llamada).aprobar())


def test_expone_solo_herramientas_de_lectura():
    async def _():
        async with Client(servidor) as cliente:
            return (await cliente.list_tools()).tools

    herramientas = asyncio.run(_())
    assert {h.name for h in herramientas} == {"mi_decision", "comparar_finalistas", "ficha_modelo", "y_si_cambio"}
    assert all(h.annotations and h.annotations.read_only_hint for h in herramientas)


def test_sin_aprobacion_del_experto_no_ensena_nada():
    r = llamar("mi_decision")
    assert r.is_error
    assert "hasn't reviewed" in r.content[0].text


def test_vista_previa_marca_el_borrador(monkeypatch):
    monkeypatch.setenv("HILO_MCP_VISTA_PREVIA", "1")
    r = llamar("mi_decision")
    assert not r.is_error
    assert r.structured_content["estado"] == "Draft (preview)"


def test_mi_decision_tras_aprobar():
    aprobar("llamada_01")
    d = llamar("mi_decision").structured_content
    assert d["estado"] == "Reviewed by the expert"
    assert d["cliente"] == "Marta" and d["experto"] == "Laura"
    assert [f["id"] for f in d["finalistas"]] == ["aurea_brisa_lr", "aurea_terra"]
    assert d["recomendacion"]["de"] == "Laura"
    assert d["necesidades"][0]["importancia"] == "Must-have"
    assert d["pagina"].endswith("/decision/llamada_01")


def test_cada_conector_ve_solo_su_llamada(monkeypatch):
    aprobar("llamada_01")
    aprobar("llamada_02")
    monkeypatch.setenv("HILO_LLAMADA", "llamada_02")
    assert llamar("mi_decision").structured_content["cliente"] == "Javier"
    monkeypatch.setenv("HILO_LLAMADA", "llamada_99")
    assert llamar("mi_decision").is_error


def _cifras(texto: str) -> set[int]:
    """Whole numbers as English writes them (37,900)."""
    return {int(n.replace(",", "")) for n in re.findall(r"\d[\d,]*", texto) if n.replace(",", "").isdigit()}


def test_cero_cifras_inventadas_en_la_comparativa():
    aprobar("llamada_01")
    c = llamar("comparar_finalistas").structured_content
    permitidas = set()
    for m in catalogo.values():
        for v in m.model_dump().values():
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                permitidas |= _cifras(str(v).replace(".0", ""))
    for fila in c["filas"]:
        for valor in fila["valores"].values():
            assert _cifras(valor) <= permitidas | {10, 80}, valor


def test_ficha_modelo_por_nombre_corto():
    aprobar("llamada_01")
    f = llamar("ficha_modelo", {"modelo": "Terra"}).structured_content
    assert f["id"] == "aurea_terra" and f["es_finalista"]
    assert f["datos"]["Seats"] == str(catalogo["aurea_terra"].plazas)
    assert llamar("ficha_modelo", {"modelo": "Tesla"}).is_error


def test_y_si_cambio_recalcula_sin_tocar_la_ficha():
    aprobar("llamada_01")
    e = llamar("y_si_cambio", {"criterio": "plazas", "valor": ">= 7", "importancia": "alta"}).structured_content
    assert e["finalistas_despues"] == ["Aurea Terra PHEV"]
    assert "Out: Aurea Brisa Long Range" in e["que_cambia"]
    assert "would no longer fit" in e["que_cambia"]
    assert almacen.cargar("llamada_01").finalistas == ["aurea_brisa_lr", "aurea_terra"]


@pytest.mark.parametrize("criterio", ["inventado", "precio"])
def test_y_si_cambio_rechaza_criterios_desconocidos(criterio):
    aprobar("llamada_01")
    assert llamar("y_si_cambio", {"criterio": criterio, "valor": "1"}).is_error


def test_en_espanol_con_hilo_idioma(monkeypatch):
    import conector_mcp.servidor as servidor_mcp

    aprobar("llamada_01")
    monkeypatch.setattr(servidor_mcp, "IDIOMA", "es")
    d = llamar("mi_decision").structured_content
    assert d["estado"] == "Revisada por el experto"
    assert d["necesidades"][0]["importancia"] == "Imprescindible"
    assert d["finalistas"][0]["precio_tarifa"] == "37.900 €"
