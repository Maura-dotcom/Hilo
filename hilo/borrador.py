"""Crea el borrador de la ficha de decisión que el experto revisa en el panel.

- Criterios: los extrae el modelo de lenguaje (en modo simulado, sin API).
- Finalistas: las reglas de ``hilo.comparativa``.
- Recomendación, dudas, clips y siguiente paso: en el prototipo salen de las
  notas del experto (``data/evaluacion``); en el panel el experto las edita.
"""

from __future__ import annotations

import json

from hilo import almacen
from hilo.catalogo import RAIZ, cargar_catalogo
from hilo.comparativa import elegir_finalistas, puntuar
from hilo.extraccion import extraer_criterios
from hilo.llm import ClienteLLM
from hilo.modelos import Criterio, EstadoFicha, FichaDecision, segundos
from hilo.transcripcion import leer

DIR_NOTAS = RAIZ / "data" / "evaluacion"


def notas_del_experto(llamada: str) -> dict:
    return json.loads((DIR_NOTAS / f"{llamada}.json").read_text(encoding="utf-8"))


def crear_borrador(llamada: str, *, cliente: ClienteLLM | None = None) -> FichaDecision:
    catalogo = cargar_catalogo()
    criterios = extraer_criterios(leer(llamada), cliente=cliente)
    finalistas = elegir_finalistas(criterios, catalogo)
    notas = notas_del_experto(llamada)
    recomendacion = notas.get("recomendacion")
    if recomendacion and recomendacion["modelo"] not in finalistas:
        recomendacion = None  # el experto tendrá que elegir en el panel
    return FichaDecision.model_validate(
        {
            **{k: notas[k] for k in ("id", "cliente", "experto", "fecha_llamada", "dudas_pendientes", "clips", "siguiente_paso")},
            "criterios": [c.model_dump() for c in criterios],
            "finalistas": finalistas,
            "recomendacion": recomendacion,
            "estado": EstadoFicha.BORRADOR,
        }
    )


def ficha_actual(llamada: str) -> FichaDecision:
    """La ficha guardada si existe; si no, un borrador nuevo."""
    return almacen.cargar(llamada) or crear_borrador(llamada)


def finalistas_por_momento(criterios: list[Criterio]) -> list[dict]:
    """Cómo cambian los finalistas a medida que avanza la llamada.

    Para el panel: cada vez que aparece un criterio nuevo se recalculan.
    """
    catalogo = cargar_catalogo()
    ordenados = sorted(criterios, key=lambda c: segundos(c.momento))
    pasos = []
    for i, c in enumerate(ordenados, start=1):
        vistos = ordenados[:i]
        finalistas = elegir_finalistas(vistos, catalogo)
        if not pasos or pasos[-1]["finalistas"] != finalistas:
            # Por qué se queda fuera cada descartado (criterios que no cumple).
            motivos = {m.id: puntuar(m, vistos).falla for m in catalogo.values() if m.id not in finalistas}
            pasos.append({"momento": c.momento, "finalistas": finalistas, "motivos": motivos})
    return pasos
