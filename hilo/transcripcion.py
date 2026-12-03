"""Lee las transcripciones de ``data/transcripciones``.

Formato de cada línea:  ``[mm:ss] Nombre: lo que dice``.
Las líneas que empiezan por ``#`` son la cabecera y se ignoran.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from hilo.catalogo import RAIZ

DIR_TRANSCRIPCIONES = RAIZ / "data" / "transcripciones"
_LINEA = re.compile(r"^\[(\d{2}:\d{2})\]\s*([^:]+):\s*(.*)$")


@dataclass(frozen=True)
class Linea:
    momento: str
    hablante: str
    texto: str


def parsear(texto: str) -> list[Linea]:
    lineas = []
    for cruda in texto.splitlines():
        m = _LINEA.match(cruda.strip())
        if m:
            lineas.append(Linea(*m.groups()))
    return lineas


def llamadas_disponibles() -> list[str]:
    return sorted(p.stem for p in DIR_TRANSCRIPCIONES.glob("*.txt"))


def leer(llamada: str) -> str:
    if llamada not in llamadas_disponibles():
        raise KeyError(llamada)
    return (DIR_TRANSCRIPCIONES / f"{llamada}.txt").read_text(encoding="utf-8")
