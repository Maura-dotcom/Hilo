"""Simulated mode: answers like the language model without calling the API.

Used to develop, run the demo and run everything with no key and no cost.
The answers come from the hand-written records in ``data/evaluacion``,
so it only works with the calls in ``data/transcripciones``.

Note: in this mode the evaluation always comes out perfect. It measures nothing
about the model; it only checks that the rest of the system works.
"""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any

from hilo.catalogo import RAIZ

DIR_TRANSCRIPCIONES = RAIZ / "data" / "transcripciones"
DIR_EVALUACION = RAIZ / "data" / "evaluacion"


class ClienteSimulado:
    """Mimics ``anthropic.Anthropic().beta.messages.parse``."""

    def __init__(self) -> None:
        self.beta = SimpleNamespace(messages=SimpleNamespace(parse=self._parse))
        self.llamadas = 0

    def _parse(self, *, messages: list[dict[str, Any]], output_format: type, **_: Any):
        self.llamadas += 1
        texto = messages[-1]["content"]
        llamada = _llamada_en(texto)
        esperada = json.loads((DIR_EVALUACION / f"{llamada}.json").read_text(encoding="utf-8"))
        respuesta = _RESPUESTAS[output_format.__name__](esperada)
        return SimpleNamespace(stop_reason="end_turn", parsed_output=output_format.model_validate(respuesta))


def _llamada_en(texto: str) -> str:
    for ruta in sorted(DIR_TRANSCRIPCIONES.glob("*.txt")):
        if ruta.read_text(encoding="utf-8") in texto:
            return ruta.stem
    from hilo.llm import ErrorLLM

    raise ErrorLLM(
        "in simulated mode only the calls in data/transcripciones can be used; "
        "set HILO_MODO=real to use the API"
    )


def _criterios(esperada: dict[str, Any]) -> dict[str, Any]:
    return {
        "criterios": [
            {
                "criterio": c["criterio"],
                "valor": str(c["valor"]),
                "importancia": c["importancia"],
                "momento": c["momento"],
                "cita": c.get("cita") or "",
            }
            for c in esperada["criterios"]
        ]
    }


# One answer generator for each format the model is asked for.
_RESPUESTAS = {"CriteriosExtraidos": _criterios}
