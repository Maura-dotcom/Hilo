"""Extrae los criterios del cliente a partir de la transcripción de una llamada.

Flujo:
1. El modelo lee la transcripción y devuelve criterios con un formato fijo.
2. Nuestro código los valida con Pydantic (``hilo.modelos.Criterio``) y
   comprueba que cada «momento» existe de verdad en la llamada.
3. Si algo falla, se reintenta una vez explicándole al modelo el error.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, ValidationError

from hilo.llm import ClienteLLM, ErrorLLM, crear_cliente, pedir_estructurado
from hilo.modelos import Criterio

# Nombres recomendados. El modelo puede crear otros (en snake_case) si
# ninguno encaja, pero así las llamadas se pueden comparar entre sí.
VOCABULARIO = {
    "presupuesto_eur": "dinero máximo que quiere gastar (valor tipo '<= 38000')",
    "plazas": "número de plazas que necesita (valor numérico)",
    "autonomia_km": "autonomía mínima que pide (valor tipo '>= 400')",
    "carga": "dónde puede cargar el coche (garaje, calle, trabajo...)",
    "maletero": "necesidad de espacio de carga",
    "km_diarios": "kilómetros que hace en un día normal (valor numérico)",
    "facil_de_aparcar": "necesita un coche pequeño o fácil de aparcar",
    "posicion_conduccion": "preferencia de altura al volante",
    "etiqueta_dgt": "etiqueta ambiental que necesita (por ejemplo '0')",
    "traccion": "necesidad de tracción total",
}

SISTEMA = """Eres el asistente de un experto de ventas de coches durante una videollamada.
Tu trabajo es leer la transcripción y anotar los CRITERIOS DEL CLIENTE: lo que el cliente
necesita o quiere, tal y como lo dice él.

Reglas:
- Solo criterios del cliente. No anotes lo que propone el experto ni datos de los coches.
- Un criterio por tema. Si el cliente cambia de opinión, quédate con lo último que decide.
- "momento" es la marca de tiempo [mm:ss] de la línea donde el cliente lo dice, copiada tal cual.
- "importancia": "alta" si el cliente lo presenta como imprescindible o lo repite;
  "media" si es una preferencia clara pero negociable; "baja" si es contexto útil.
- "valor" en texto breve. Si es un número exacto, escribe solo el número ("5").
  Para límites usa ">= 400" o "<= 38000". No inventes cifras que el cliente no dijo.
- "cita": copia literal y corta de la frase del cliente que lo justifica.
- Usa estos nombres de criterio cuando encajen; si no, crea uno en snake_case:
{vocabulario}"""


class CriterioExtraido(BaseModel):
    """Formato que pedimos al modelo (simple a propósito)."""

    criterio: str = Field(description="nombre en snake_case")
    valor: str
    importancia: Literal["alta", "media", "baja"]
    momento: str = Field(description="marca de tiempo mm:ss de la transcripción")
    cita: str


class CriteriosExtraidos(BaseModel):
    criterios: list[CriterioExtraido]


def momentos_de(transcripcion: str) -> set[str]:
    """Marcas de tiempo [mm:ss] que aparecen al principio de cada línea."""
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
    """Convierte y valida. Devuelve (criterios válidos, errores encontrados)."""
    momentos = momentos_de(transcripcion)
    criterios: list[Criterio] = []
    errores: list[str] = []
    vistos: set[str] = set()
    for i, e in enumerate(extraidos.criterios):
        try:
            c = _a_criterio(e)
        except ValidationError as err:
            errores.append(f"criterio {i} ({e.criterio}): {err.errors()[0]['msg']}")
            continue
        if c.momento not in momentos:
            errores.append(f"criterio {c.criterio}: el momento {c.momento} no existe en la transcripción")
            continue
        if c.criterio in vistos:
            errores.append(f"criterio {c.criterio}: está repetido")
            continue
        vistos.add(c.criterio)
        criterios.append(c)
    if not criterios:
        errores.append("no se ha extraído ningún criterio")
    return criterios, errores


def extraer_criterios(
    transcripcion: str,
    *,
    cliente: ClienteLLM | None = None,
    modelo: str | None = None,
) -> list[Criterio]:
    """Extrae y valida los criterios. Reintenta una vez si hay errores."""
    cliente = cliente or crear_cliente()
    sistema = SISTEMA.format(
        vocabulario="\n".join(f"  - {k}: {v}" for k, v in VOCABULARIO.items())
    )
    peticion = f"<transcripcion>\n{transcripcion}\n</transcripcion>\n\nExtrae los criterios del cliente."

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
            # Un único mensaje nuevo con la respuesta anterior y sus errores.
            peticion += (
                f"\n\nUn primer intento devolvió:\n<intento>\n{extraidos.model_dump_json()}\n</intento>\n"
                "Tiene estos errores:\n- " + "\n- ".join(errores) + "\n"
                "Corrígelos y devuelve la lista completa de criterios."
            )
    raise ErrorLLM("extracción no válida tras reintentar: " + "; ".join(errores))


def extraer_de_archivo(ruta: Path, **kwargs) -> list[Criterio]:
    return extraer_criterios(ruta.read_text(encoding="utf-8"), **kwargs)
