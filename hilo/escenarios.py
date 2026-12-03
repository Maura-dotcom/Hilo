"""«¿Y si…?»: recalcula los finalistas si el cliente cambia una necesidad.

Usa las mismas reglas que Hilo usó en la llamada (``hilo.comparativa``). No guarda nada
ni cambia la recomendación del experto: es una simulación para pensar en voz alta.
Lo usan la página «Tu decisión» y el conector MCP.
"""

from __future__ import annotations

from hilo.comparativa import _limite, describir_deseo, elegir_finalistas, puntuar
from hilo.modelos import Criterio, FichaDecision, Importancia, ModeloCoche
from hilo.pagina import NOMBRES, nombre_criterio


class CriterioDesconocido(ValueError):
    pass


def _euros(n: float) -> str:
    return f"{int(n):,} €".replace(",", ".")


def simular(ficha: FichaDecision, catalogo: dict[str, ModeloCoche], criterio: str, valor: str | int,
            importancia: Importancia | None = None) -> dict:
    if criterio not in NOMBRES:
        raise CriterioDesconocido(f"No sé comprobar «{criterio}». Los criterios son: {', '.join(NOMBRES)}.")
    experto = ficha.experto.replace("_", " ").title()
    anterior = next((c for c in ficha.criterios if c.criterio == criterio), None)
    nuevo = Criterio(criterio=criterio, valor=valor, momento="00:00",
                     importancia=importancia or (anterior.importancia if anterior else Importancia.MEDIA))
    criterios = [c for c in ficha.criterios if c.criterio != criterio] + [nuevo]
    antes, despues = list(ficha.finalistas), elegir_finalistas(criterios, catalogo)

    partes = []
    entran = [catalogo[m].nombre for m in despues if m not in antes]
    if entran:
        partes.append("Entra " + " y ".join(entran) + ".")
    for m in (m for m in antes if m not in despues):
        motivos = [nombre_criterio(c) for c in puntuar(catalogo[m], criterios).falla]
        partes.append(f"Sale {catalogo[m].nombre}" + (f" (no cumple: {', '.join(motivos)})." if motivos else "."))
    rec = ficha.recomendacion
    sigue = bool(rec and rec.modelo in despues)
    if rec and not sigue:
        partes.append(f"La recomendación de {experto} ({catalogo[rec.modelo].nombre}) ya no encajaría.")
    return {
        "cambio": f"{nombre_criterio(criterio)}: "
                  + (f"antes {describir_deseo(anterior)}, ahora " if anterior else "nuevo, ") + describir_deseo(nuevo),
        "finalistas_antes": [catalogo[m].nombre for m in antes],
        "finalistas_despues": [catalogo[m].nombre for m in despues],
        "ids_despues": despues,
        "que_cambia": " ".join(partes) or "Los finalistas no cambian.",
        "recomendacion_del_experto": catalogo[rec.modelo].nombre if rec else None,
        "recomendacion_sigue": sigue,
        "aviso": f"Es una simulación con reglas: no cambia tu ficha. Coméntalo con {experto} si lo ves claro.",
    }


def propuestas(ficha: FichaDecision) -> list[dict]:
    """Hasta tres preguntas «¿Y si…?» que tienen sentido para este cliente."""
    criterios = {c.criterio: c for c in ficha.criterios}
    salida = []
    if "plazas" in criterios and (lim := _limite(criterios["plazas"].valor)):
        if lim[1] < 7:
            salida.append({"pregunta": "¿Y si un día fuerais siete?", "criterio": "plazas", "valor": ">= 7"})
        else:
            salida.append({"pregunta": "¿Y si os bastaran cinco plazas?", "criterio": "plazas", "valor": ">= 5"})
    if "presupuesto_eur" in criterios and (lim := _limite(criterios["presupuesto_eur"].valor)):
        mas = round(lim[1] * 1.12 / 1000) * 1000
        salida.append({"pregunta": f"¿Y si estiro el presupuesto a {_euros(mas)}?", "criterio": "presupuesto_eur",
                       "valor": f"<= {mas}"})
    if "autonomia_km" in criterios and (lim := _limite(criterios["autonomia_km"].valor)):
        menos = max(200, int(lim[1]) - 150)
        salida.append({"pregunta": f"¿Y si me bastaran {menos} km de autonomía?", "criterio": "autonomia_km",
                       "valor": f">= {menos}"})
    elif "etiqueta_dgt" not in criterios:
        salida.append({"pregunta": "¿Y si necesito la etiqueta cero?", "criterio": "etiqueta_dgt", "valor": "0"})
    return salida[:3]
