"""Instant answers to the client's questions, without a language model.

When the client asks something that is already on the official sheets (price,
range, boot…), Hilo answers right away with those figures. Everything else is
answered by the advisor from their panel; and even when Hilo answers, the
advisor always sees the question in case they want to add something.

These are keyword rules on purpose: zero API spend and zero made-up figures.
They understand questions in English and Spanish. In real mode they could be
replaced by the language model with the same tools as the MCP connector.
"""

from __future__ import annotations

import re
import unicodedata

from hilo.comparativa import _formatear
from hilo.idioma import _
from hilo.modelos import FichaDecision, ModeloCoche

# topic -> (keywords without accents, in Spanish and English; how a model's figure is written)
TEMAS: dict[str, tuple[tuple[str, ...], callable]] = {
    "precio": (("precio", "cuesta", "cuest", "vale ", "dinero", "euros", "€", "pagar", "caro", "barato",
                "price", "cost", "how much", "money", "expensive", "cheap"),
               lambda m: _("{precio} list price", precio=_formatear(m.precio_tarifa_eur, "€"))),
    "autonomia": (("autonomia", "kilometros", " km", "llegar", "viaje", "aguanta", "bateria",
                   "range", "battery", "trip", "kilometres", "kilometers", "miles"),
                  lambda m: _formatear(m.autonomia_wltp_km, "km") + " WLTP"
                  + (_(" ({km} electric)", km=_formatear(m.autonomia_electrica_km, "km"))
                     if m.autonomia_electrica_km and m.autonomia_electrica_km != m.autonomia_wltp_km else "")),
    "carga": (("carga", "cargar", "enchuf", "cargador", "wallbox", "charg", "plug"),
              lambda m: (_("home charging at {kw}", kw=_formatear(m.carga_ac_kw, "kW"))
                         + (_(", fast 10 to 80% in {min}", min=_formatear(m.carga_dc_10_80_min, "min"))
                            if m.carga_dc_10_80_min else ""))
              if m.carga_ac_kw else _("it doesn't plug in")),
    "maletero": (("maletero", "equipaje", "maleta", "litros", "carrito", "cabe",
                  "boot", "trunk", "luggage", "suitcase", "litres", "liters", "pushchair", "stroller", "fit"),
                 lambda m: _("{litros} boot", litros=_formatear(m.maletero_litros, "l"))),
    "plazas": (("plazas", "asientos", "sentar", "caben", "siete", "cinco", "ninos", "familia",
                "seats", "seat ", "seven", "five", "kids", "children", "family"),
               lambda m: _("{n} seats", n=m.plazas)),
    "etiqueta": (("etiqueta", "dgt", "zona de bajas", "zbe", "centro", "label", "low emission", "city centre"),
                 lambda m: _("{etiqueta} label", etiqueta=m.etiqueta_dgt)),
    "garantia": (("garantia", "warranty", "guarantee"),
                 lambda m: _("{anos}-year warranty", anos=m.garantia_anos)
                 + (_(" and {anos} on the battery", anos=m.garantia_bateria_anos) if m.garantia_bateria_anos else "")),
    "potencia": (("potencia", "caballos", " cv", "acelera", "corre ", "power", "horsepower", " hp", "accelerat", "fast "),
                 lambda m: _("{cv} hp, 0 to 100 in {s}", cv=m.potencia_cv, s=_formatear(m.aceleracion_0_100_s, "s"))),
    "tamano": (("largo", "mide", "medida", "tamano", "aparcar", "long", "length", "size", "park"),
               lambda m: _("{mm} long", mm=_formatear(m.longitud_mm, "mm"))),
}
POR_QUE = ("por que", "recomend", "elegir", "decidir", "why", "choose", "decide")


def _normalizar(texto: str) -> str:
    sin_tildes = unicodedata.normalize("NFKD", texto.lower())
    return " " + "".join(c for c in sin_tildes if not unicodedata.combining(c)) + " "


def responder_desde_ficha(texto: str, ficha: FichaDecision, catalogo: dict[str, ModeloCoche]) -> str | None:
    """An answer with figures from the official sheets, or None if Hilo doesn't know."""
    t = _normalizar(texto)
    temas = [tema for tema, (claves, _escribir) in TEMAS.items() if any(c in t for c in claves)]
    partes = []
    if temas:
        for mid in ficha.finalistas:
            m = catalogo[mid]
            datos = "; ".join(TEMAS[tema][1](m) for tema in temas)
            partes.append(f"{m.nombre}: {datos}.")
    rec = ficha.recomendacion
    if rec and any(c in t for c in POR_QUE):
        experto = ficha.experto.replace("_", " ").title()
        partes.append(_("{experto} recommended the {modelo} to you: “{motivo}”", experto=experto,
                        modelo=catalogo[rec.modelo].nombre, motivo=_(rec.motivo)))
    if not partes:
        return None
    return re.sub(r"\s+", " ", " ".join(partes)).strip()
