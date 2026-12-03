"""The next step the client requests from "Your decision".

- Test drive: model, day and time.
- Quote: model.
- Talk again: day and time of the call.

The client requests and the advisor confirms from their panel. The slots are
fixed in the prototype (no real dealership calendar).
"""

from __future__ import annotations

from datetime import date, timedelta

from hilo.idioma import _, dia_corto
from hilo.modelos import FichaDecision, ModeloCoche

HORAS = ("10:00", "11:30", "13:00", "17:00", "18:30")
PIDE = {  # type -> (asks for a model, asks for day and time)
    "prueba_conduccion": (True, True),
    "presupuesto": (True, False),
    "nueva_llamada": (False, True),
    "ninguno": (False, True),
}
TITULO = {
    "prueba_conduccion": "Test drive",
    "presupuesto": "Quote",
    "nueva_llamada": "Call with your advisor",
    "ninguno": "Call with your advisor",
}


class SolicitudNoValida(ValueError):
    pass


def dias_disponibles(ficha: FichaDecision, hoy: date | None = None, cuantos: int = 6) -> list[date]:
    """The next working days (no Sundays) from the day after the call or today."""
    dia = max(hoy or date.today(), ficha.fecha_llamada)
    dias = []
    while len(dias) < cuantos:
        dia += timedelta(days=1)
        if dia.weekday() != 6:
            dias.append(dia)
    return dias


def validar(ficha: FichaDecision, modelo: str | None, fecha: str | None, hora: str | None,
            hoy: date | None = None) -> tuple[str | None, str | None, str | None]:
    pide_modelo, pide_cita = PIDE[ficha.siguiente_paso.tipo]
    if pide_modelo:
        if modelo not in ficha.finalistas:
            raise SolicitudNoValida(_("Choose one of your finalists"))
    else:
        modelo = None
    if pide_cita:
        validos = {d.isoformat() for d in dias_disponibles(ficha, hoy)}
        if fecha not in validos:
            raise SolicitudNoValida(_("Choose one of the available days"))
        if hora not in HORAS:
            raise SolicitudNoValida(_("Choose one of the available times"))
    else:
        fecha = hora = None
    return modelo, fecha, hora


def describir(solicitud: dict, catalogo: dict[str, ModeloCoche]) -> str:
    """"Aurea Brisa Long Range · Thu 11 Dec · 17:00"."""
    partes = []
    if solicitud.get("modelo"):
        partes.append(catalogo[solicitud["modelo"]].nombre)
    if solicitud.get("fecha"):
        partes.append(dia_corto(date.fromisoformat(solicitud["fecha"])))
    if solicitud.get("hora"):
        partes.append(solicitud["hora"])
    return " · ".join(partes)
