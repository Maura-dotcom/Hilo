"""El siguiente paso que el cliente pide desde «Tu decisión».

- Prueba de conducción: modelo, día y hora.
- Presupuesto: modelo.
- Volver a hablar: día y hora de la llamada.

El cliente solicita y el experto confirma desde su panel. Los huecos son fijos
en el prototipo (sin calendario real del concesionario).
"""

from __future__ import annotations

from datetime import date, timedelta

from hilo.modelos import FichaDecision, ModeloCoche

HORAS = ("10:00", "11:30", "13:00", "17:00", "18:30")
DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
PIDE = {  # tipo -> (pide modelo, pide día y hora)
    "prueba_conduccion": (True, True),
    "presupuesto": (True, False),
    "nueva_llamada": (False, True),
    "ninguno": (False, True),
}
TITULO = {
    "prueba_conduccion": "Prueba de conducción",
    "presupuesto": "Presupuesto",
    "nueva_llamada": "Llamada con tu experto",
    "ninguno": "Llamada con tu experto",
}


class SolicitudNoValida(ValueError):
    pass


def dias_disponibles(ficha: FichaDecision, hoy: date | None = None, cuantos: int = 6) -> list[date]:
    """Los próximos días laborables (sin domingos) a partir del día siguiente a la llamada o a hoy."""
    dia = max(hoy or date.today(), ficha.fecha_llamada)
    dias = []
    while len(dias) < cuantos:
        dia += timedelta(days=1)
        if dia.weekday() != 6:
            dias.append(dia)
    return dias


def dia_corto(d: date) -> str:
    return f"{DIAS[d.weekday()][:3]} {d.day} {MESES[d.month - 1]}"


def validar(ficha: FichaDecision, modelo: str | None, fecha: str | None, hora: str | None,
            hoy: date | None = None) -> tuple[str | None, str | None, str | None]:
    pide_modelo, pide_cita = PIDE[ficha.siguiente_paso.tipo]
    if pide_modelo:
        if modelo not in ficha.finalistas:
            raise SolicitudNoValida("Elige uno de tus finalistas")
    else:
        modelo = None
    if pide_cita:
        validos = {d.isoformat() for d in dias_disponibles(ficha, hoy)}
        if fecha not in validos:
            raise SolicitudNoValida("Elige uno de los días disponibles")
        if hora not in HORAS:
            raise SolicitudNoValida("Elige una de las horas disponibles")
    else:
        fecha = hora = None
    return modelo, fecha, hora


def describir(solicitud: dict, catalogo: dict[str, ModeloCoche]) -> str:
    """«Aurea Brisa Long Range · jue 11 dic · 17:00»."""
    partes = []
    if solicitud.get("modelo"):
        partes.append(catalogo[solicitud["modelo"]].nombre)
    if solicitud.get("fecha"):
        partes.append(dia_corto(date.fromisoformat(solicitud["fecha"])))
    if solicitud.get("hora"):
        partes.append(solicitud["hora"])
    return " · ".join(partes)
