"""Lista para la prueba de conducción, hecha con lo que el cliente contó en la llamada.

Cada punto sale de una necesidad suya (o de una duda pendiente) y lleva el
porqué, para que en el concesionario no se le olvide comprobar lo importante.
Sin modelo de lenguaje: reglas sencillas sobre la ficha y la transcripción.
"""

from __future__ import annotations

import re

from hilo.comparativa import _limite
from hilo.modelos import FichaDecision, ModeloCoche

FAMILIA = (("mi marido", "tu marido"), ("mi mujer", "tu mujer"), ("mi pareja", "tu pareja"))


def _numero(valor) -> int | None:
    limite = _limite(valor)
    return int(limite[1]) if limite else None


def _kw(valor: float) -> str:
    return f"{valor:g}".replace(".", ",")


def checklist_prueba(ficha: FichaDecision, modelo: ModeloCoche, lineas: list | None = None) -> list[dict]:
    """[{"texto", "porque"}] para probar ``modelo``. El orden sigue la importancia de cada necesidad."""
    dicho = " ".join(l.texto.lower() for l in (lineas or []) if l.hablante.lower() != ficha.experto)
    items: list[dict] = []

    def poner(texto: str, porque: str) -> None:
        if all(i["texto"] != texto for i in items):
            items.append({"texto": texto, "porque": porque})

    orden = {"alta": 0, "media": 1, "baja": 2}
    for c in sorted(ficha.criterios, key=lambda c: orden[c.importancia.value]):
        n = _numero(c.valor)
        if c.criterio == "plazas":
            if re.search(r"\b(los|mis|dos|tres) (niños|hijos)\b|sillit|bebé", dicho):
                poner("Lleva las sillitas de los niños y móntalas en la fila de atrás",
                      f"Necesitas {n or modelo.plazas} plazas y viajáis con niños")
            if modelo.plazas >= 7:
                poner("Sienta a alguien en la tercera fila y abátela tú mismo", "Las 7 plazas son imprescindibles para ti")
            elif (n or modelo.plazas) > 2:
                poner(f"Sentaos todos los que vais a ir ({n or modelo.plazas})", "Comprueba el espacio real atrás")
        elif c.criterio == "maletero":
            poner(f"Lleva lo que sueles cargar y mételo en el maletero ({modelo.maletero_litros} l)",
                  f"Nos dijiste: {c.valor}")
        elif c.criterio == "autonomia_km":
            poner("Haz un tramo de autovía y mira el consumo en el ordenador de a bordo",
                  f"Necesitas al menos {n} km de autonomía" if n else "La autonomía te importa")
        elif c.criterio == "carga" and modelo.carga_ac_kw:
            if "sin garaje" in str(c.valor).lower():
                poner(f"Pide que te enseñen a cargar en un cargador de la calle ({_kw(modelo.carga_dc_kw or modelo.carga_ac_kw)} kW)",
                      f"Tu caso: {c.valor}")
            else:
                poner(f"Pide que te enseñen el cable y cómo se carga en casa ({_kw(modelo.carga_ac_kw)} kW)",
                      f"Tu caso: {c.valor}")
        elif c.criterio == "km_diarios" and n:
            poner(f"Si puedes, haz tu trayecto de cada día (unos {n} km)", "Es el uso que más vas a hacer")
        elif c.criterio == "facil_de_aparcar":
            poner(f"Aparca en una calle estrecha y prueba las cámaras ({modelo.longitud_mm / 1000:.2f} m de largo)".replace(".", ","),
                  f"Nos dijiste: {c.valor}")
        elif c.criterio == "posicion_conduccion":
            poner("Ajusta el asiento y comprueba si vas tan alto como te gusta", "Ir alto es importante para ti")
        elif c.criterio == "traccion":
            poner("Pregunta cómo funciona la tracción total en nieve o caminos", f"Nos dijiste: {c.valor}")
        elif c.criterio == "presupuesto_eur":
            poner("Pide el precio final por escrito, con ofertas y financiación",
                  f"Tu presupuesto: hasta {n:,} €".replace(",", ".") if n else "El precio te importa")

    for duda in ficha.dudas_pendientes:
        if "prueba" in duda.lower():
            poner(duda[0].upper() + duda[1:], "Quedó pendiente en la llamada")
    for suyo, tuyo in FAMILIA:
        if suyo in dicho:
            poner(f"Que conduzca también {tuyo}", "No estuvo en la llamada y también va a usar el coche")
            break
    return items
