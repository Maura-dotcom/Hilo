""""What's changed since your call": price, stock and offers for your finalists.

In the prototype the notices are simulated (``data/aurea/novedades.json``). At a
real dealership they would come from its stock and pricing system. If a price
drops, the same rule checks again whether it now fits the budget.
"""

from __future__ import annotations

import json
from datetime import timedelta
from functools import lru_cache

from hilo.catalogo import RAIZ
from hilo.comparativa import evaluar
from hilo.idioma import _, euros, fecha_corta
from hilo.modelos import FichaDecision, ModeloCoche

RUTA = RAIZ / "data" / "aurea" / "novedades.json"


@lru_cache
def _todas() -> list[dict]:
    return json.loads(RUTA.read_text(encoding="utf-8"))["novedades"]


def novedades(ficha: FichaDecision, catalogo: dict[str, ModeloCoche]) -> list[dict]:
    """News about the client's finalists, most recent first."""
    presupuesto = next((c for c in ficha.criterios if c.criterio == "presupuesto_eur"), None)
    salida = []
    for n in _todas():
        if n["modelo"] not in ficha.finalistas:
            continue
        modelo = catalogo[n["modelo"]]
        dia = ficha.fecha_llamada + timedelta(days=n["dias_despues"])
        aviso = {**n, "titulo": _(n["titulo"]), "texto": _(n["texto"]), "nombre_modelo": modelo.nombre,
                 "fecha": fecha_corta(dia), "orden": n["dias_despues"]}
        if n.get("precio_nuevo_eur"):
            antes, ahora = modelo.precio_tarifa_eur, n["precio_nuevo_eur"]
            aviso.update(precio_antes=euros(antes), precio_ahora=euros(ahora), ahorro=euros(antes - ahora))
            if presupuesto:
                cumplia = evaluar(modelo, presupuesto)
                cumple = evaluar(modelo.model_copy(update={"precio_tarifa_eur": ahora}), presupuesto)
                if cumple and not cumplia:
                    aviso["efecto"] = _("It now fits your budget.")
                elif cumple:
                    aviso["efecto"] = _("Still within your budget, with more room to spare.")
                elif cumple is False:
                    aviso["efecto"] = _("Even so, it's still over your budget.")
        salida.append(aviso)
    return sorted(salida, key=lambda a: -a["orden"])
