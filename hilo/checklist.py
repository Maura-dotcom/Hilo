"""Test-drive checklist, built from what the client said during the call.

Each item comes from one of their needs (or an open question) and carries the
reason, so that at the dealership they don't forget to check what matters.
No language model: simple rules over the decision record and the transcript
(the calls are in Spanish, so the patterns look for Spanish words).
"""

from __future__ import annotations

import re

from hilo.comparativa import _limite
from hilo.idioma import _, decimal, euros
from hilo.modelos import FichaDecision, ModeloCoche

# (what the client says in Spanish, how the checklist names that person)
FAMILIA = (("mi marido", "your husband"), ("mi mujer", "your wife"), ("mi pareja", "your partner"))


def _numero(valor) -> int | None:
    limite = _limite(valor)
    return int(limite[1]) if limite else None


def checklist_prueba(ficha: FichaDecision, modelo: ModeloCoche, lineas: list | None = None) -> list[dict]:
    """[{"texto", "porque"}] to try out ``modelo``. Ordered by the importance of each need."""
    dicho = " ".join(l.texto.lower() for l in (lineas or []) if l.hablante.lower() != ficha.experto)
    items: list[dict] = []

    def poner(texto: str, porque: str) -> None:
        if all(i["texto"] != texto for i in items):
            items.append({"texto": texto, "porque": porque})

    orden = {"alta": 0, "media": 1, "baja": 2}
    for c in sorted(ficha.criterios, key=lambda c: orden[c.importancia.value]):
        n = _numero(c.valor)
        dijo = _("You told us: {valor}", valor=_(str(c.valor)))
        if c.criterio == "plazas":
            if re.search(r"\b(los|mis|dos|tres) (niños|hijos)\b|sillit|bebé", dicho):
                poner(_("Bring the children's car seats and fit them in the back row"),
                      _("You need {n} seats and travel with children", n=n or modelo.plazas))
            if modelo.plazas >= 7:
                poner(_("Have someone sit in the third row and fold it down yourself"),
                      _("The 7 seats are a must-have for you"))
            elif (n or modelo.plazas) > 2:
                poner(_("Sit everyone who will travel in it ({n})", n=n or modelo.plazas),
                      _("Check the real space in the back"))
        elif c.criterio == "maletero":
            poner(_("Bring what you usually carry and put it in the boot ({litros} l)", litros=modelo.maletero_litros),
                  dijo)
        elif c.criterio == "autonomia_km":
            poner(_("Drive a stretch of motorway and check the consumption on the trip computer"),
                  _("You need at least {n} km of range", n=n) if n else _("Range matters to you"))
        elif c.criterio == "carga" and modelo.carga_ac_kw:
            if "sin garaje" in str(c.valor).lower():
                poner(_("Ask them to show you how to charge at a street charger ({kw} kW)",
                        kw=decimal(modelo.carga_dc_kw or modelo.carga_ac_kw)), _("Your case: {valor}", valor=_(str(c.valor))))
            else:
                poner(_("Ask them to show you the cable and how to charge at home ({kw} kW)", kw=decimal(modelo.carga_ac_kw)),
                      _("Your case: {valor}", valor=_(str(c.valor))))
        elif c.criterio == "km_diarios" and n:
            poner(_("If you can, drive your daily route (about {n} km)", n=n), _("It's what you'll do most"))
        elif c.criterio == "facil_de_aparcar":
            poner(_("Park on a narrow street and try the cameras ({m} m long)", m=decimal(round(modelo.longitud_mm / 1000, 2))),
                  dijo)
        elif c.criterio == "posicion_conduccion":
            poner(_("Adjust the seat and check you sit as high as you like"), _("Sitting high matters to you"))
        elif c.criterio == "traccion":
            poner(_("Ask how all-wheel drive works on snow or dirt roads"), dijo)
        elif c.criterio == "presupuesto_eur":
            poner(_("Ask for the final price in writing, with offers and financing"),
                  _("Your budget: up to {cifra}", cifra=euros(n)) if n else _("The price matters to you"))

    for duda in ficha.dudas_pendientes:
        if "prueba" in duda.lower():
            poner(_(duda), _("Left open in the call"))
    for suyo, tuyo in FAMILIA:
        if suyo in dicho:
            poner(_("Have {persona} drive it too", persona=_(tuyo)),
                  _("They weren't on the call and will also use the car"))
            break
    return items
