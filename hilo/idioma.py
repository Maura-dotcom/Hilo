"""Languages: English by default, Spanish as an option.

How translation works (one function, ``_``):

- **Interface text** is written in English in the code and templates, and
  ``hilo/idiomas/es.json`` translates it to Spanish.
- **Demo content** (the calls happened in Spanish: transcripts, the client's
  quotes, the advisor's words, product highlights) is stored in Spanish, and
  ``hilo/idiomas/en.json`` translates it to English.

``_(text)`` looks the text up in the catalog of the current language and
returns it unchanged if there is no entry, so text typed by people (questions,
notes, comments) is always shown as written.

The current language lives in a context variable: the web app sets it on each
request (``?lang=es`` or the ``hilo_lang`` cookie) and the MCP connector reads
``HILO_IDIOMA``.
"""

from __future__ import annotations

import json
from contextlib import contextmanager
from contextvars import ContextVar
from functools import lru_cache
from pathlib import Path

IDIOMAS = ("en", "es")
POR_DEFECTO = "en"
COOKIE = "hilo_lang"
DIR_CATALOGOS = Path(__file__).resolve().parent / "idiomas"

_actual: ContextVar[str] = ContextVar("idioma", default=POR_DEFECTO)


def idioma() -> str:
    """The current language: "en" or "es"."""
    return _actual.get()


def elegir(valor: str | None) -> str:
    """A valid language code, or the default."""
    return valor if valor in IDIOMAS else POR_DEFECTO


def usar(valor: str | None):
    """Sets the current language and returns the token to undo it."""
    return _actual.set(elegir(valor))


def restaurar(token) -> None:
    _actual.reset(token)


@contextmanager
def en_idioma(valor: str):
    token = usar(valor)
    try:
        yield
    finally:
        _actual.reset(token)


def _leer(valor: str) -> dict[str, str]:
    ruta = DIR_CATALOGOS / f"{valor}.json"
    return json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else {}


@lru_cache
def catalogo(valor: str) -> dict[str, str]:
    """The catalog for ``valor`` plus the other catalogs read backwards, so a text
    known in either language can be shown in the other one (for example, the
    advisor's words approved in English and later read in Spanish)."""
    salida: dict[str, str] = {}
    for otro in IDIOMAS:
        if otro != valor:
            salida.update({traducido: original for original, traducido in _leer(otro).items()})
    salida.update(_leer(valor))
    return salida


def _(texto: str, **valores) -> str:
    """Translates ``texto`` to the current language and fills in ``{placeholders}``."""
    if texto is None:
        return texto
    traducido = catalogo(idioma()).get(texto, texto)
    return traducido.format(**valores) if valores else traducido


def comillas(texto: str) -> str:
    """Quotes as each language writes them: “…” in English, «…» in Spanish."""
    return f"“{texto}”" if idioma() == "en" else f"«{texto}»"


# --- Numbers and dates ---------------------------------------------------------

MESES = {
    "en": ["January", "February", "March", "April", "May", "June", "July",
           "August", "September", "October", "November", "December"],
    "es": ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
           "agosto", "septiembre", "octubre", "noviembre", "diciembre"],
}
DIAS = {
    "en": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
    "es": ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"],
}


def miles(n: float) -> str:
    """37900 -> "37,900" in English, "37.900" in Spanish."""
    texto = f"{round(n):,}"
    return texto if idioma() == "en" else texto.replace(",", ".")


def euros(n: float) -> str:
    """37900 -> "€37,900" in English, "37.900 €" in Spanish."""
    return f"€{miles(n)}" if idioma() == "en" else f"{miles(n)} €"


def decimal(n: float) -> str:
    """7.4 -> "7.4" in English, "7,4" in Spanish (without trailing zeros)."""
    texto = f"{n:g}"
    return texto if idioma() == "en" else texto.replace(".", ",")


def fecha_larga(d) -> str:
    """"10 December" / "10 de diciembre"."""
    mes = MESES[idioma()][d.month - 1]
    return f"{d.day} {mes}" if idioma() == "en" else f"{d.day} de {mes}"


def fecha_corta(d) -> str:
    """"10 Dec" / "10 dic"."""
    return f"{d.day} {MESES[idioma()][d.month - 1][:3]}"


def dia_corto(d) -> str:
    """"Thu 11 Dec" / "jue 11 dic"."""
    return f"{DIAS[idioma()][d.weekday()]} {fecha_corta(d)}"
