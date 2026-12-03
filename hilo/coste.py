"""Real 5-year cost of each finalist: purchase + energy + insurance + maintenance.

The purchase price comes from the official sheet. The rest (real consumption,
insurance, maintenance, electricity and petrol prices) is FICTIONAL Aurea Motors
data (``data/aurea/costes.json``), so the page marks it as an estimate. It is
for comparing finalists with each other, not for budgeting.
"""

from __future__ import annotations

import json
from functools import lru_cache

from hilo.catalogo import RAIZ
from hilo.comparativa import _limite
from hilo.idioma import _, decimal
from hilo.modelos import FichaDecision, ModeloCoche

RUTA = RAIZ / "data" / "aurea" / "costes.json"


@lru_cache
def supuestos() -> dict:
    return json.loads(RUTA.read_text(encoding="utf-8"))


def _criterio(ficha: FichaDecision, nombre: str):
    return next((c for c in ficha.criterios if c.criterio == nombre), None)


def km_diarios(ficha: FichaDecision) -> float | None:
    c = _criterio(ficha, "km_diarios")
    limite = _limite(c.valor) if c else None
    return limite[1] if limite else None


def km_anuales(ficha: FichaDecision) -> int:
    """The km a day the client mentioned × days of use; if they didn't say, the default average."""
    s = supuestos()
    diarios = km_diarios(ficha)
    if diarios:
        return int(round(diarios * s["dias_de_uso_al_ano"], -2))
    return s["km_anuales_por_defecto"]


def carga_en_casa(ficha: FichaDecision) -> bool:
    """If they said they have no garage, they charge on the street (more expensive)."""
    c = _criterio(ficha, "carga")
    return not (c and "sin garaje" in str(c.valor).lower())


def fraccion_electrica(modelo: ModeloCoche, ficha: FichaDecision) -> float:
    """Share of the km driven on electricity. 1 for a pure electric car."""
    if modelo.motorizacion.value == "electrico":
        return 1.0
    if not modelo.autonomia_electrica_km:
        return 0.0
    if not carga_en_casa(ficha):
        return 0.2
    diarios = km_diarios(ficha)
    if not diarios:
        return 0.5
    return round(min(1.0, modelo.autonomia_electrica_km / diarios) * 0.9, 2)  # long trips run on petrol


def euros_por_km(modelo: ModeloCoche, ficha: FichaDecision) -> float:
    s = supuestos()
    datos = s["modelos"][modelo.id]
    kwh = s["luz_en_casa_eur_kwh"] if carga_en_casa(ficha) else s["carga_publica_eur_kwh"]
    f = fraccion_electrica(modelo, ficha)
    electrico = datos["consumo_kwh_100km"] / 100 * kwh
    gasolina = datos.get("consumo_litros_100km", 0) / 100 * s["gasolina_eur_litro"]
    return round(f * electrico + (1 - f) * gasolina, 4)


def coste(modelo: ModeloCoche, ficha: FichaDecision, km: int | None = None) -> dict:
    s = supuestos()
    datos, anos = s["modelos"][modelo.id], s["anos"]
    km = km or km_anuales(ficha)
    eur_km = euros_por_km(modelo, ficha)
    partes = {
        "compra": modelo.precio_tarifa_eur,
        "energia": round(anos * km * eur_km),
        "seguro": anos * datos["seguro_anual_eur"],
        "mantenimiento": anos * datos["mantenimiento_anual_eur"],
    }
    total = sum(partes.values())
    return {
        "id": modelo.id, "nombre": modelo.nombre, **partes, "total": total,
        "uso_al_mes": round((total - partes["compra"]) / (anos * 12)),
        # To recalculate on the page when the km change (same formula):
        "eur_km": eur_km, "fijo_anual": datos["seguro_anual_eur"] + datos["mantenimiento_anual_eur"],
    }


def comparar(ficha: FichaDecision, catalogo: dict[str, ModeloCoche]) -> dict:
    """5-year cost of each finalist, cheapest first, with the assumptions explained."""
    s = supuestos()
    filas = sorted((coste(catalogo[m], ficha) for m in ficha.finalistas if m in s["modelos"]),
                   key=lambda c: c["total"])
    diarios = km_diarios(ficha)
    casa = carga_en_casa(ficha)
    return {
        "anos": s["anos"],
        "km_anuales": km_anuales(ficha),
        "de_donde_km": (_("the {km} km a day you told us × {dias} days", km=int(diarios), dias=s["dias_de_uso_al_ano"])
                        if diarios else _("the average for a driver in Spain")),
        "carga": _("charging mostly at home") if casa else _("charging on the street, which costs more"),
        "precios": _("electricity €{casa}/kWh at home, €{calle}/kWh on the street, petrol €{gasolina}/l",
                     casa=decimal(s["luz_en_casa_eur_kwh"]), calle=decimal(s["carga_publica_eur_kwh"]),
                     gasolina=decimal(s["gasolina_eur_litro"])),
        "filas": filas,
        "diferencia": filas[-1]["total"] - filas[0]["total"] if len(filas) > 1 else 0,
    }
