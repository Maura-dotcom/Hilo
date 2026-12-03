"""Respuestas al momento a las dudas del cliente, sin modelo de lenguaje.

Cuando el cliente pregunta algo que ya está en las fichas oficiales (precio,
autonomía, maletero…), Hilo contesta al instante con esas cifras. Todo lo demás
lo contesta el experto desde su panel; y aunque Hilo conteste, el experto ve
siempre la pregunta por si quiere añadir algo.

Son reglas por palabras clave a propósito: cero gasto de API y cero cifras
inventadas. En modo real se podría cambiar por el modelo de lenguaje con las
mismas herramientas que el conector MCP.
"""

from __future__ import annotations

import re
import unicodedata

from hilo.comparativa import _formatear
from hilo.modelos import FichaDecision, ModeloCoche

# tema -> (palabras clave sin tildes, cómo se escribe el dato de un modelo)
TEMAS: dict[str, tuple[tuple[str, ...], callable]] = {
    "precio": (("precio", "cuesta", "cuest", "vale ", "dinero", "euros", "€", "pagar", "caro", "barato"),
               lambda m: _formatear(m.precio_tarifa_eur, "€") + " de tarifa"),
    "autonomia": (("autonomia", "kilometros", " km", "llegar", "viaje", "aguanta", "bateria"),
                  lambda m: _formatear(m.autonomia_wltp_km, "km") + " WLTP"
                  + (f" ({_formatear(m.autonomia_electrica_km, 'km')} en eléctrico)"
                     if m.autonomia_electrica_km and m.autonomia_electrica_km != m.autonomia_wltp_km else "")),
    "carga": (("carga", "cargar", "enchuf", "cargador", "wallbox"),
              lambda m: f"carga en casa a {_formatear(m.carga_ac_kw, 'kW')}"
              + (f", rápida del 10 al 80 % en {_formatear(m.carga_dc_10_80_min, 'min')}" if m.carga_dc_10_80_min else "")
              if m.carga_ac_kw else "no se enchufa"),
    "maletero": (("maletero", "equipaje", "maleta", "litros", "carrito", "cabe"),
                 lambda m: _formatear(m.maletero_litros, "l") + " de maletero"),
    "plazas": (("plazas", "asientos", "sentar", "caben", "siete", "cinco", "ninos", "familia"),
               lambda m: f"{m.plazas} plazas"),
    "etiqueta": (("etiqueta", "dgt", "zona de bajas", "zbe", "centro"),
                 lambda m: f"etiqueta {m.etiqueta_dgt}"),
    "garantia": (("garantia",),
                 lambda m: f"{m.garantia_anos} años de garantía"
                 + (f" y {m.garantia_bateria_anos} de batería" if m.garantia_bateria_anos else "")),
    "potencia": (("potencia", "caballos", " cv", "acelera", "corre "),
                 lambda m: f"{m.potencia_cv} CV, de 0 a 100 en {_formatear(m.aceleracion_0_100_s, 's')}"),
    "tamano": (("largo", "mide", "medida", "tamano", "aparcar"),
               lambda m: f"{_formatear(m.longitud_mm, 'mm')} de largo"),
}
POR_QUE = ("por que", "recomend", "elegir", "decidir")


def _normalizar(texto: str) -> str:
    sin_tildes = unicodedata.normalize("NFKD", texto.lower())
    return " " + "".join(c for c in sin_tildes if not unicodedata.combining(c)) + " "


def responder_desde_ficha(texto: str, ficha: FichaDecision, catalogo: dict[str, ModeloCoche]) -> str | None:
    """Una respuesta con cifras de las fichas oficiales, o None si no se sabe."""
    t = _normalizar(texto)
    temas = [tema for tema, (claves, _) in TEMAS.items() if any(c in t for c in claves)]
    partes = []
    if temas:
        for mid in ficha.finalistas:
            m = catalogo[mid]
            datos = "; ".join(TEMAS[tema][1](m) for tema in temas)
            partes.append(f"{m.nombre}: {datos}.")
    rec = ficha.recomendacion
    if rec and any(c in t for c in POR_QUE):
        experto = ficha.experto.replace("_", " ").title()
        partes.append(f"{experto} te recomendó el {catalogo[rec.modelo].nombre}: «{rec.motivo}»")
    if not partes:
        return None
    return re.sub(r"\s+", " ", " ".join(partes)).strip()
