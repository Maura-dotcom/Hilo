"""Carga las fichas oficiales de producto desde ``data/fichas``."""

from __future__ import annotations

import json
from pathlib import Path

from hilo.modelos import FichaDecision, ModeloCoche

RAIZ = Path(__file__).resolve().parent.parent
DIR_FICHAS = RAIZ / "data" / "fichas"


def cargar_catalogo(directorio: Path = DIR_FICHAS) -> dict[str, ModeloCoche]:
    """Devuelve {id: ModeloCoche}. Falla si un archivo no cumple el formato."""
    catalogo: dict[str, ModeloCoche] = {}
    for ruta in sorted(directorio.glob("*.json")):
        modelo = ModeloCoche.model_validate(json.loads(ruta.read_text(encoding="utf-8")))
        if modelo.id != ruta.stem:
            raise ValueError(f"{ruta.name}: el id «{modelo.id}» no coincide con el nombre del archivo")
        catalogo[modelo.id] = modelo
    return catalogo


def comprobar_contra_catalogo(ficha: FichaDecision, catalogo: dict[str, ModeloCoche]) -> None:
    """Falla si la ficha menciona modelos que no existen en el catálogo."""
    desconocidos = [m for m in ficha.finalistas if m not in catalogo]
    if desconocidos:
        raise ValueError(f"finalistas fuera del catálogo: {', '.join(desconocidos)}")
