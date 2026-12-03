"""«Qué ha cambiado desde tu llamada»: precio, stock y ofertas de tus finalistas.

En el prototipo los avisos son simulados (``data/aurea/novedades.json``). En un
concesionario real vendrían de su sistema de stock y tarifas. Si un precio baja,
se vuelve a comprobar con la misma regla si ahora entra en el presupuesto.
"""

from __future__ import annotations

import json
from datetime import timedelta
from functools import lru_cache

from hilo.catalogo import RAIZ
from hilo.comparativa import evaluar
from hilo.modelos import FichaDecision, ModeloCoche

RUTA = RAIZ / "data" / "aurea" / "novedades.json"
MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]


@lru_cache
def _todas() -> list[dict]:
    return json.loads(RUTA.read_text(encoding="utf-8"))["novedades"]


def _euros(n: int) -> str:
    return f"{n:,} €".replace(",", ".")


def novedades(ficha: FichaDecision, catalogo: dict[str, ModeloCoche]) -> list[dict]:
    """Las novedades de los finalistas del cliente, las más recientes primero."""
    presupuesto = next((c for c in ficha.criterios if c.criterio == "presupuesto_eur"), None)
    salida = []
    for n in _todas():
        if n["modelo"] not in ficha.finalistas:
            continue
        modelo = catalogo[n["modelo"]]
        dia = ficha.fecha_llamada + timedelta(days=n["dias_despues"])
        aviso = {**n, "nombre_modelo": modelo.nombre, "fecha": f"{dia.day} {MESES[dia.month - 1]}", "orden": n["dias_despues"]}
        if n.get("precio_nuevo_eur"):
            antes, ahora = modelo.precio_tarifa_eur, n["precio_nuevo_eur"]
            aviso.update(precio_antes=_euros(antes), precio_ahora=_euros(ahora), ahorro=_euros(antes - ahora))
            if presupuesto:
                cumplia = evaluar(modelo, presupuesto)
                cumple = evaluar(modelo.model_copy(update={"precio_tarifa_eur": ahora}), presupuesto)
                if cumple and not cumplia:
                    aviso["efecto"] = "Ahora entra en tu presupuesto."
                elif cumple:
                    aviso["efecto"] = "Sigue dentro de tu presupuesto, con más margen."
                elif cumple is False:
                    aviso["efecto"] = "Aun así, sigue por encima de tu presupuesto."
        salida.append(aviso)
    return sorted(salida, key=lambda a: -a["orden"])
