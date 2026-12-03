"""Coste real a 5 años de cada finalista: compra + energía + seguro + mantenimiento.

El precio de compra sale de la ficha oficial. El resto (consumo real, seguro,
mantenimiento, precio de la luz y de la gasolina) son datos FICTICIOS de Aurea
Motors (``data/aurea/costes.json``), así que la página lo marca como estimación.
Sirve para comparar los finalistas entre sí, no para presupuestar.
"""

from __future__ import annotations

import json
from functools import lru_cache

from hilo.catalogo import RAIZ
from hilo.comparativa import _limite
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
    """Los km al día que dijo el cliente × días de uso; si no lo dijo, la media por defecto."""
    s = supuestos()
    diarios = km_diarios(ficha)
    if diarios:
        return int(round(diarios * s["dias_de_uso_al_ano"], -2))
    return s["km_anuales_por_defecto"]


def carga_en_casa(ficha: FichaDecision) -> bool:
    """Si contó que no tiene garaje, carga en la calle (más cara)."""
    c = _criterio(ficha, "carga")
    return not (c and "sin garaje" in str(c.valor).lower())


def fraccion_electrica(modelo: ModeloCoche, ficha: FichaDecision) -> float:
    """Qué parte de los km se hacen en eléctrico. 1 en un eléctrico puro."""
    if modelo.motorizacion.value == "electrico":
        return 1.0
    if not modelo.autonomia_electrica_km:
        return 0.0
    if not carga_en_casa(ficha):
        return 0.2
    diarios = km_diarios(ficha)
    if not diarios:
        return 0.5
    return round(min(1.0, modelo.autonomia_electrica_km / diarios) * 0.9, 2)  # los viajes largos van en gasolina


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
        # Para recalcular en la página al mover los km (misma fórmula):
        "eur_km": eur_km, "fijo_anual": datos["seguro_anual_eur"] + datos["mantenimiento_anual_eur"],
    }


def comparar(ficha: FichaDecision, catalogo: dict[str, ModeloCoche]) -> dict:
    """Coste a 5 años de cada finalista, del más barato al más caro, con los supuestos explicados."""
    s = supuestos()
    filas = sorted((coste(catalogo[m], ficha) for m in ficha.finalistas if m in s["modelos"]),
                   key=lambda c: c["total"])
    diarios = km_diarios(ficha)
    casa = carga_en_casa(ficha)
    return {
        "anos": s["anos"],
        "km_anuales": km_anuales(ficha),
        "de_donde_km": (f"{int(diarios)} km al día que nos contaste × {s['dias_de_uso_al_ano']} días"
                        if diarios else "la media de un conductor en España"),
        "carga": ("cargando sobre todo en casa" if casa else "cargando en la calle, que es más caro"),
        "precios": (f"luz {str(s['luz_en_casa_eur_kwh']).replace('.', ',')} €/kWh en casa, "
                    f"{str(s['carga_publica_eur_kwh']).replace('.', ',')} €/kWh en la calle, "
                    f"gasolina {str(s['gasolina_eur_litro']).replace('.', ',')} €/l"),
        "filas": filas,
        "diferencia": filas[-1]["total"] - filas[0]["total"] if len(filas) > 1 else 0,
    }
