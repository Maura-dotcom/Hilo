"""Loads the official product sheets from ``data/fichas``."""

from __future__ import annotations

import json
from pathlib import Path

from hilo.modelos import FichaDecision, ModeloCoche

RAIZ = Path(__file__).resolve().parent.parent
DIR_FICHAS = RAIZ / "data" / "fichas"


def cargar_catalogo(directorio: Path = DIR_FICHAS) -> dict[str, ModeloCoche]:
    """Returns {id: ModeloCoche}. Fails if a file does not match the format."""
    catalogo: dict[str, ModeloCoche] = {}
    for ruta in sorted(directorio.glob("*.json")):
        modelo = ModeloCoche.model_validate(json.loads(ruta.read_text(encoding="utf-8")))
        if modelo.id != ruta.stem:
            raise ValueError(f"{ruta.name}: the id \"{modelo.id}\" does not match the file name")
        catalogo[modelo.id] = modelo
    return catalogo


def comprobar_contra_catalogo(ficha: FichaDecision, catalogo: dict[str, ModeloCoche]) -> None:
    """Fails if the record mentions models that are not in the catalogue."""
    desconocidos = [m for m in ficha.finalistas if m not in catalogo]
    if desconocidos:
        raise ValueError(f"finalists not in the catalogue: {', '.join(desconocidos)}")
