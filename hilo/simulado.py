"""Modo simulado: responde como el modelo de lenguaje sin llamar a la API.

Sirve para desarrollar, hacer la demo y ejecutar todo sin clave ni gasto.
Las respuestas salen de las fichas escritas a mano en ``data/evaluacion``,
así que solo funciona con las llamadas de ``data/transcripciones``.

Ojo: en este modo la evaluación siempre sale perfecta. No mide nada del
modelo; solo comprueba que el resto del sistema funciona.
"""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any

from hilo.catalogo import RAIZ

DIR_TRANSCRIPCIONES = RAIZ / "data" / "transcripciones"
DIR_EVALUACION = RAIZ / "data" / "evaluacion"


class ClienteSimulado:
    """Imita ``anthropic.Anthropic().beta.messages.parse``."""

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
        "en modo simulado solo se pueden usar las llamadas de data/transcripciones; "
        "pon HILO_MODO=real para usar la API"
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


# Un generador de respuesta por cada formato que se le pide al modelo.
_RESPUESTAS = {"CriteriosExtraidos": _criterios}
