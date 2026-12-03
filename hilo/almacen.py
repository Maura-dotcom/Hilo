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


# --- Preguntas del cliente al experto -----------------------------------------


def _conectar_preguntas() -> sqlite3.Connection:
    conexion = _conectar()
    conexion.row_factory = sqlite3.Row
    conexion.execute(
        """CREATE TABLE IF NOT EXISTS preguntas (
               id INTEGER PRIMARY KEY AUTOINCREMENT,
               llamada TEXT NOT NULL,
               texto TEXT NOT NULL,
               respuesta_hilo TEXT,
               respuesta_experto TEXT,
               creada TEXT NOT NULL DEFAULT (datetime('now')),
               respondida TEXT
           )"""
    )
    return conexion


def guardar_pregunta(llamada: str, texto: str, respuesta_hilo: str | None) -> dict:
    with closing(_conectar_preguntas()) as c, c:
        cursor = c.execute(
            "INSERT INTO preguntas (llamada, texto, respuesta_hilo) VALUES (?, ?, ?)",
            (llamada, texto, respuesta_hilo),
        )
        fila = c.execute("SELECT * FROM preguntas WHERE id = ?", (cursor.lastrowid,)).fetchone()
    return dict(fila)


def listar_preguntas(llamada: str) -> list[dict]:
    with closing(_conectar_preguntas()) as c:
        filas = c.execute("SELECT * FROM preguntas WHERE llamada = ? ORDER BY id", (llamada,)).fetchall()
    return [dict(f) for f in filas]


def responder_pregunta(llamada: str, pregunta_id: int, texto: str) -> dict | None:
    with closing(_conectar_preguntas()) as c, c:
        c.execute(
            """UPDATE preguntas SET respuesta_experto = ?, respondida = datetime('now')
               WHERE id = ? AND llamada = ?""",
            (texto, pregunta_id, llamada),
        )
        fila = c.execute("SELECT * FROM preguntas WHERE id = ? AND llamada = ?", (pregunta_id, llamada)).fetchone()
    return dict(fila) if fila else None


def borrar_preguntas(llamada: str) -> None:
    with closing(_conectar_preguntas()) as c, c:
        c.execute("DELETE FROM preguntas WHERE llamada = ?", (llamada,))


# --- Siguiente paso: lo que el cliente solicita (prueba, presupuesto, llamada) -----


def _conectar_solicitudes() -> sqlite3.Connection:
    conexion = _conectar()
    conexion.row_factory = sqlite3.Row
    conexion.execute(
        """CREATE TABLE IF NOT EXISTS solicitudes (
               llamada TEXT PRIMARY KEY,
               tipo TEXT NOT NULL,
               modelo TEXT,
               fecha TEXT,
               hora TEXT,
               estado TEXT NOT NULL DEFAULT 'pendiente',
               nota_experto TEXT,
               creada TEXT NOT NULL DEFAULT (datetime('now')),
               confirmada TEXT
           )"""
    )
    return conexion


def guardar_solicitud(llamada: str, tipo: str, modelo: str | None, fecha: str | None, hora: str | None) -> dict:
    """Una solicitud por cliente: si vuelve a pedir, se cambia y queda pendiente otra vez."""
    with closing(_conectar_solicitudes()) as c, c:
        c.execute(
            """INSERT INTO solicitudes (llamada, tipo, modelo, fecha, hora) VALUES (?, ?, ?, ?, ?)
               ON CONFLICT(llamada) DO UPDATE SET
                 tipo = excluded.tipo, modelo = excluded.modelo, fecha = excluded.fecha, hora = excluded.hora,
                 estado = 'pendiente', nota_experto = NULL, confirmada = NULL, creada = datetime('now')""",
            (llamada, tipo, modelo, fecha, hora),
        )
    return cargar_solicitud(llamada)


def cargar_solicitud(llamada: str) -> dict | None:
    with closing(_conectar_solicitudes()) as c:
        fila = c.execute("SELECT * FROM solicitudes WHERE llamada = ?", (llamada,)).fetchone()
    return dict(fila) if fila else None


def confirmar_solicitud(llamada: str, nota: str | None) -> dict | None:
    with closing(_conectar_solicitudes()) as c, c:
        c.execute(
            """UPDATE solicitudes SET estado = 'confirmada', nota_experto = ?, confirmada = datetime('now')
               WHERE llamada = ?""",
            (nota or None, llamada),
        )
    return cargar_solicitud(llamada)


def borrar_solicitud(llamada: str) -> None:
    with closing(_conectar_solicitudes()) as c, c:
        c.execute("DELETE FROM solicitudes WHERE llamada = ?", (llamada,))


# --- Decidir en familia: cada uno elige su favorito y deja un comentario -------


def _conectar_votos() -> sqlite3.Connection:
    conexion = _conectar()
    conexion.row_factory = sqlite3.Row
    conexion.execute(
        """CREATE TABLE IF NOT EXISTS votos (
               llamada TEXT NOT NULL,
               clave TEXT NOT NULL,
               nombre TEXT NOT NULL,
               modelo TEXT NOT NULL,
               comentario TEXT,
               creado TEXT NOT NULL DEFAULT (datetime('now')),
               PRIMARY KEY (llamada, clave)
           )"""
    )
    return conexion


def guardar_voto(llamada: str, nombre: str, modelo: str, comentario: str | None) -> list[dict]:
    """Un voto por persona: si vuelve a votar, se cambia el suyo."""
    with closing(_conectar_votos()) as c, c:
        c.execute(
            """INSERT INTO votos (llamada, clave, nombre, modelo, comentario) VALUES (?, ?, ?, ?, ?)
               ON CONFLICT(llamada, clave) DO UPDATE SET
                 nombre = excluded.nombre, modelo = excluded.modelo, comentario = excluded.comentario,
                 creado = datetime('now')""",
            (llamada, nombre.casefold(), nombre, modelo, comentario or None),
        )
    return listar_votos(llamada)


def listar_votos(llamada: str) -> list[dict]:
    with closing(_conectar_votos()) as c:
        filas = c.execute("SELECT nombre, modelo, comentario, creado FROM votos WHERE llamada = ? ORDER BY creado, nombre",
                          (llamada,)).fetchall()
    return [dict(f) for f in filas]


def borrar_votos(llamada: str) -> None:
    with closing(_conectar_votos()) as c, c:
        c.execute("DELETE FROM votos WHERE llamada = ?", (llamada,))


# --- «Ya he decidido»: el cliente cierra su ficha con su elección --------------


def _conectar_decisiones() -> sqlite3.Connection:
    conexion = _conectar()
    conexion.row_factory = sqlite3.Row
    conexion.execute(
        """CREATE TABLE IF NOT EXISTS decisiones (
               llamada TEXT PRIMARY KEY,
               modelo TEXT NOT NULL,
               comentario TEXT,
               creada TEXT NOT NULL DEFAULT (datetime('now'))
           )"""
    )
    return conexion


def guardar_decision(llamada: str, modelo: str, comentario: str | None) -> dict:
    with closing(_conectar_decisiones()) as c, c:
        c.execute(
            """INSERT INTO decisiones (llamada, modelo, comentario) VALUES (?, ?, ?)
               ON CONFLICT(llamada) DO UPDATE SET modelo = excluded.modelo, comentario = excluded.comentario,
                 creada = datetime('now')""",
            (llamada, modelo, comentario or None),
        )
    return cargar_decision(llamada)


def cargar_decision(llamada: str) -> dict | None:
    with closing(_conectar_decisiones()) as c:
        fila = c.execute("SELECT * FROM decisiones WHERE llamada = ?", (llamada,)).fetchone()
    return dict(fila) if fila else None


def borrar_decision(llamada: str) -> None:
    with closing(_conectar_decisiones()) as c, c:
        c.execute("DELETE FROM decisiones WHERE llamada = ?", (llamada,))
