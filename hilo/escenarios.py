""""What if…?": recalculates the finalists if the client changes one need.

It uses the same rules Hilo used during the call (``hilo.comparativa``). It saves
nothing and does not change the advisor's recommendation: it is a simulation to
think out loud. Used by the "Your decision" page and the MCP connector.
"""

from __future__ import annotations

from hilo.comparativa import _limite, describir_deseo, elegir_finalistas, puntuar
from hilo.idioma import _, euros
from hilo.modelos import Criterio, FichaDecision, Importancia, ModeloCoche
from hilo.pagina import NOMBRES, nombre_criterio


class CriterioDesconocido(ValueError):
    pass


def _y(nombres: list[str]) -> str:
    return f" {_('and')} ".join(nombres)


def simular(ficha: FichaDecision, catalogo: dict[str, ModeloCoche], criterio: str, valor: str | int,
            importancia: Importancia | None = None) -> dict:
    if criterio not in NOMBRES:
        raise CriterioDesconocido(_("I can't check “{criterio}”. The criteria are: {lista}.",
                                    criterio=criterio, lista=", ".join(NOMBRES)))
    experto = ficha.experto.replace("_", " ").title()
    anterior = next((c for c in ficha.criterios if c.criterio == criterio), None)
    nuevo = Criterio(criterio=criterio, valor=valor, momento="00:00",
                     importancia=importancia or (anterior.importancia if anterior else Importancia.MEDIA))
    criterios = [c for c in ficha.criterios if c.criterio != criterio] + [nuevo]
    antes, despues = list(ficha.finalistas), elegir_finalistas(criterios, catalogo)

    partes = []
    entran = [catalogo[m].nombre for m in despues if m not in antes]
    if entran:
        partes.append(_("In: {modelos}.", modelos=_y(entran)))
    for m in (m for m in antes if m not in despues):
        motivos = [nombre_criterio(c) for c in puntuar(catalogo[m], criterios).falla]
        partes.append(_("Out: {modelo} (fails: {motivos}).", modelo=catalogo[m].nombre, motivos=", ".join(motivos))
                      if motivos else _("Out: {modelo}.", modelo=catalogo[m].nombre))
    rec = ficha.recomendacion
    sigue = bool(rec and rec.modelo in despues)
    if rec and not sigue:
        partes.append(_("{experto}'s recommendation ({modelo}) would no longer fit.",
                        experto=experto, modelo=catalogo[rec.modelo].nombre))
    cambio = (_("{criterio}: before {antes}, now {ahora}", criterio=nombre_criterio(criterio),
                antes=describir_deseo(anterior), ahora=describir_deseo(nuevo)) if anterior
              else _("{criterio}: new, {ahora}", criterio=nombre_criterio(criterio), ahora=describir_deseo(nuevo)))
    return {
        "cambio": cambio,
        "finalistas_antes": [catalogo[m].nombre for m in antes],
        "finalistas_despues": [catalogo[m].nombre for m in despues],
        "ids_despues": despues,
        "que_cambia": " ".join(partes) or _("The finalists don't change."),
        "recomendacion_del_experto": catalogo[rec.modelo].nombre if rec else None,
        "recomendacion_sigue": sigue,
        "aviso": _("It's a rule-based simulation: it doesn't change your page. Talk it over with {experto} "
                   "if you're sure.", experto=experto),
    }


def propuestas(ficha: FichaDecision) -> list[dict]:
    """Up to three "What if…?" questions that make sense for this client."""
    criterios = {c.criterio: c for c in ficha.criterios}
    salida = []
    if "plazas" in criterios and (lim := _limite(criterios["plazas"].valor)):
        if lim[1] < 7:
            salida.append({"pregunta": _("What if there were seven of you one day?"), "criterio": "plazas", "valor": ">= 7"})
        else:
            salida.append({"pregunta": _("What if five seats were enough?"), "criterio": "plazas", "valor": ">= 5"})
    if "presupuesto_eur" in criterios and (lim := _limite(criterios["presupuesto_eur"].valor)):
        mas = round(lim[1] * 1.12 / 1000) * 1000
        salida.append({"pregunta": _("What if I stretch the budget to {cifra}?", cifra=euros(mas)),
                       "criterio": "presupuesto_eur", "valor": f"<= {mas}"})
    if "autonomia_km" in criterios and (lim := _limite(criterios["autonomia_km"].valor)):
        menos = max(200, int(lim[1]) - 150)
        salida.append({"pregunta": _("What if {km} km of range were enough?", km=menos), "criterio": "autonomia_km",
                       "valor": f">= {menos}"})
    elif "etiqueta_dgt" not in criterios:
        salida.append({"pregunta": _("What if I need the zero-emissions label?"), "criterio": "etiqueta_dgt",
                       "valor": "0"})
    return salida[:3]
