"""Guarda las fichas de decisión en SQLite (un solo archivo, cero configuración).

La base de datos está en ``data/hilo.sqlite3`` (fuera de Git); se puede
cambiar con la variable ``HILO_DB``.
"""

from __future__ import annotations

import os
import sqlite3
from contextlib import closing
from pathlib import Path

from hilo.catalogo import RAIZ
from hilo.modelos import FichaDecision


def ruta_db() -> Path:
    return Path(os.environ.get("HILO_DB") or RAIZ / "data" / "hilo.sqlite3")


def _conectar() -> sqlite3.Connection:
    conexion = sqlite3.connect(ruta_db())
    conexion.execute(
        """CREATE TABLE IF NOT EXISTS fichas (
               llamada TEXT PRIMARY KEY,
               id TEXT NOT NULL,
               estado TEXT NOT NULL,
               datos TEXT NOT NULL,
               actualizada TEXT NOT NULL DEFAULT (datetime('now'))
           )"""
    )
    return conexion


def guardar(llamada: str, ficha: FichaDecision) -> None:
    with closing(_conectar()) as c, c:
        c.execute(
            """INSERT INTO fichas (llamada, id, estado, datos) VALUES (?, ?, ?, ?)
               ON CONFLICT(llamada) DO UPDATE SET
                 id = excluded.id, estado = excluded.estado,
                 datos = excluded.datos, actualizada = datetime('now')""",
            (llamada, ficha.id, ficha.estado.value, ficha.model_dump_json()),
        )


def cargar(llamada: str) -> FichaDecision | None:
    with closing(_conectar()) as c:
        fila = c.execute("SELECT datos FROM fichas WHERE llamada = ?", (llamada,)).fetchone()
    return FichaDecision.model_validate_json(fila[0]) if fila else None


def borrar(llamada: str) -> None:
    with closing(_conectar()) as c, c:
        c.execute("DELETE FROM fichas WHERE llamada = ?", (llamada,))
