"""Extracts the client's criteria from a call transcript.

Flow:
1. The model reads the transcript and returns criteria in a fixed format.
2. Our code validates them with Pydantic (``hilo.modelos.Criterio``) and
   checks that each "momento" (timestamp) really exists in the call.
3. If something fails, it retries once, explaining the error to the model.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, ValidationError

from hilo.llm import ClienteLLM, ErrorLLM, crear_cliente, pedir_estructurado
from hilo.modelos import Criterio

# Recommended names. The model can create others (in snake_case) if
# none fits, but this way calls can be compared with each other.
VOCABULARIO = {
    "presupuesto_eur": "most money they want to spend (value like '<= 38000')",
    "plazas": "number of seats they need (numeric value)",
    "autonomia_km": "minimum range they ask for (value like '>= 400')",
    "carga": "where they can charge the car (garage, street, work...)",
    "maletero": "need for luggage space",
    "km_diarios": "kilometres they drive on a normal day (numeric value)",
    "facil_de_aparcar": "needs a small car or one that is easy to park",
    "posicion_conduccion": "preference for a high or low driving position",
    "etiqueta_dgt": "environmental label they need (for example '0')",
    "traccion": "need for all-wheel drive",
}

SISTEMA = """You are the assistant of a car sales expert during a video call.
Your job is to read the transcript and note down the CLIENT'S CRITERIA: what the client
needs or wants, as they put it.

Rules:
- Only the client's criteria. Don't note what the expert suggests or facts about the cars.
- One criterion per topic. If the client changes their mind, keep the last thing they decide.
- "momento" is the [mm:ss] timestamp of the line where the client says it, copied as is.
- "importancia": "alta" if the client presents it as a must-have or repeats it;
  "media" if it is a clear but negotiable preference; "baja" if it is useful context.
- "valor" as short text, in the language of the call. If it is an exact number, write only
  the number ("5"). For limits use ">= 400" or "<= 38000". Don't make up figures the client didn't say.
- "cita": a short, literal copy of the client's sentence that supports it, in the language of the call.
- Use these criterion names when they fit; otherwise, create one in snake_case:
{vocabulario}"""


class CriterioExtraido(BaseModel):
    """The format we ask the model for (simple on purpose)."""

    criterio: str = Field(description="name in snake_case")
    valor: str
    importancia: Literal["alta", "media", "baja"]
    momento: str = Field(description="mm:ss timestamp from the transcript")
    cita: str


class CriteriosExtraidos(BaseModel):
    criterios: list[CriterioExtraido]


def momentos_de(transcripcion: str) -> set[str]:
    """[mm:ss] timestamps at the start of each line."""
    return set(re.findall(r"^\[(\d{2}:\d{2})\]", transcripcion, re.M))


def _a_criterio(extraido: CriterioExtraido) -> Criterio:
    valor: str | int | float = extraido.valor.strip()
    if re.fullmatch(r"\d+", valor):
        valor = int(valor)
    elif re.fullmatch(r"\d+\.\d+", valor):
        valor = float(valor)
    return Criterio(
        criterio=extraido.criterio.strip().lower(),
        valor=valor,
        importancia=extraido.importancia,
        momento=extraido.momento.strip(),
        cita=extraido.cita.strip() or None,
    )


def validar(extraidos: CriteriosExtraidos, transcripcion: str) -> tuple[list[Criterio], list[str]]:
    """Converts and validates. Returns (valid criteria, errors found)."""
    momentos = momentos_de(transcripcion)
    criterios: list[Criterio] = []
    errores: list[str] = []
    vistos: set[str] = set()
    for i, e in enumerate(extraidos.criterios):
        try:
            c = _a_criterio(e)
        except ValidationError as err:
            errores.append(f"criterion {i} ({e.criterio}): {err.errors()[0]['msg']}")
            continue
        if c.momento not in momentos:
            errores.append(f"criterion {c.criterio}: the timestamp {c.momento} does not exist in the transcript")
            continue
        if c.criterio in vistos:
            errores.append(f"criterion {c.criterio}: it is repeated")
            continue
        vistos.add(c.criterio)
        criterios.append(c)
    if not criterios:
        errores.append("no criterion was extracted")
    return criterios, errores


def extraer_criterios(
    transcripcion: str,
    *,
    cliente: ClienteLLM | None = None,
    modelo: str | None = None,
) -> list[Criterio]:
    """Extracts and validates the criteria. Retries once if there are errors."""
    cliente = cliente or crear_cliente()
    sistema = SISTEMA.format(
        vocabulario="\n".join(f"  - {k}: {v}" for k, v in VOCABULARIO.items())
    )
    peticion = f"<transcripcion>\n{transcripcion}\n</transcripcion>\n\nExtract the client's criteria."

    errores: list[str] = []
    for intento in range(2):
        mensajes = [{"role": "user", "content": peticion}]
        extraidos = pedir_estructurado(
            cliente, sistema=sistema, mensajes=mensajes, formato=CriteriosExtraidos, modelo=modelo
        )
        criterios, errores = validar(extraidos, transcripcion)
        if not errores:
            return criterios
        if intento == 0:
            # A single new message with the previous answer and its errors.
            peticion += (
                f"\n\nA first attempt returned:\n<intento>\n{extraidos.model_dump_json()}\n</intento>\n"
                "It has these errors:\n- " + "\n- ".join(errores) + "\n"
                "Fix them and return the full list of criteria."
            )
    raise ErrorLLM("invalid extraction after retrying: " + "; ".join(errores))


def extraer_de_archivo(ruta: Path, **kwargs) -> list[Criterio]:
    return extraer_criterios(ruta.read_text(encoding="utf-8"), **kwargs)
