"""Hilo's MCP connector: the client's AI assistant reads their "Your decision" page.

Each connector is personal: it serves the record of ONE call (``HILO_LLAMADA``,
``llamada_01`` by default), just as the "Your decision" page belongs to a single
client. The assistant cannot see other people's records.

Hilo rules the connector follows:

- It only shows records the expert has approved. To try it before approving,
  set ``HILO_MCP_VISTA_PREVIA=1``: the draft is marked as such.
- Every figure comes from the product sheets (``data/fichas``). No tool calls a
  language model, so it doesn't spend API credit either.
- The recommendation is the expert's. "What if I change…?" recalculates the
  finalists with the same rules, but does not change the recommendation.
- Answers are in English by default; set ``HILO_IDIOMA=es`` for Spanish.

Start (stdio, for Claude desktop):  python conector_mcp/servidor.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

if __package__ in (None, ""):  # run as a script: add the repo root
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import BaseModel, Field

from hilo import almacen
from hilo.borrador import crear_borrador
from hilo.catalogo import cargar_catalogo
from hilo.comparativa import (
    _formatear,
    describir_deseo,
    tabla_comparativa,
)
from hilo.escenarios import CriterioDesconocido, simular
from hilo.idioma import _, comillas, usar
from hilo.modelos import EstadoFicha, FichaDecision, Importancia, ModeloCoche
from hilo.pagina import (
    IMPORTANCIA,
    MOTORIZACION,
    ORDEN_IMPORTANCIA,
    SIGUIENTE_PASO,
    nombre_criterio,
)
from hilo.transcripcion import llamadas_disponibles

INSTRUCCIONES = """\
You are the personal assistant of a client who is deciding which car to buy after
a video call with an expert from Aurea Motors (the fictional brand of a prototype).
These tools read their decision record, reviewed by the expert.

- Only use the figures the tools return. If a figure is missing, say so; don't estimate it.
- The recommendation is the expert's. You can explain it, but don't change it on your own.
- If the client changes their mind about what they need, use `y_si_cambio` and suggest
  they talk it over with their expert.
- Answer in the client's language, in short sentences.
"""

IDIOMA = os.environ.get("HILO_IDIOMA", "en")  # "en" (default) or "es"
usar(IDIOMA)

LECTURA = ToolAnnotations(read_only_hint=True, idempotent_hint=True, open_world_hint=False)

servidor = MCPServer(name="hilo", title="Hilo · Your decision", instructions=INSTRUCCIONES, version="0.1.0")
catalogo = cargar_catalogo()


class FichaNoDisponible(ToolError):
    """Expected error: the assistant gets the message as is and explains it to the client."""


# ---------------------------------------------------------------------------
# Which record this connector sees
# ---------------------------------------------------------------------------


def llamada_configurada() -> str:
    llamada = os.environ.get("HILO_LLAMADA", "llamada_01")
    if llamada not in llamadas_disponibles():
        raise FichaNoDisponible(_("The call {llamada} does not exist. Check HILO_LLAMADA.", llamada=comillas(llamada)))
    return llamada


def vista_previa() -> bool:
    return os.environ.get("HILO_MCP_VISTA_PREVIA", "").strip().lower() in ("1", "true", "si", "sí")


def ficha_del_cliente() -> FichaDecision:
    """The record approved by the expert (or the draft, only in preview)."""
    usar(IDIOMA)  # every tool starts here, so every answer is in the connector's language
    llamada = llamada_configurada()
    ficha = almacen.cargar(llamada)
    if ficha is not None and ficha.estado != EstadoFicha.BORRADOR:
        return ficha
    if vista_previa():
        return ficha or crear_borrador(llamada)
    raise FichaNoDisponible(_(
        "Your expert hasn't reviewed your decision record yet, so I can't show it to you. "
        "In the demo: open the expert panel, finish the call and press “Approve and send”."
    ))


def _experto(ficha: FichaDecision) -> str:
    return ficha.experto.replace("_", " ").title()


def _buscar_modelo(texto: str) -> ModeloCoche:
    clave = texto.strip().lower()
    for m in catalogo.values():
        if clave in (m.id, m.nombre.lower(), m.nombre.lower().removeprefix("aurea ")):
            return m
    parecidos = [m for m in catalogo.values() if clave and clave in m.nombre.lower()]
    if len(parecidos) == 1:  # "Terra" -> Aurea Terra PHEV
        return parecidos[0]
    nombres = ", ".join(m.nombre for m in catalogo.values())
    raise FichaNoDisponible(_("I don't know the model {modelo}. The models are: {nombres}.", modelo=comillas(texto), nombres=nombres))


# ---------------------------------------------------------------------------
# Answers (with a schema, so the assistant reads them without guessing)
# ---------------------------------------------------------------------------


class Necesidad(BaseModel):
    criterio: str = Field(description="Criterion id, to use in y_si_cambio")
    nombre: str = Field(description="Name of the need")
    lo_que_pediste: str = Field(description="What the client asked for")
    importancia: str = Field(description="Must-have, Important or Nice to have")
    tus_palabras: str | None = Field(None, description="The client's own words on the call")


class Finalista(BaseModel):
    id: str
    nombre: str
    carroceria: str
    motorizacion: str
    precio_tarifa: str
    cumple: str = Field(description="How many of the checkable needs it meets, e.g. “3 of 4”")
    no_cumple: list[str] = Field(description="The needs it misses, with the figures")


class Recomendacion(BaseModel):
    modelo: str
    nombre: str
    por_que: str = Field(description="The reason, in the expert's words")
    de: str = Field(description="Who recommends it")


class MiDecision(BaseModel):
    estado: str = Field(description="“Reviewed by the expert” or “Draft (preview)”")
    cliente: str
    experto: str
    fecha_llamada: str
    necesidades: list[Necesidad]
    finalistas: list[Finalista]
    recomendacion: Recomendacion | None
    dudas_pendientes: list[str]
    siguiente_paso: str
    pagina: str = Field(description="Link to the “Your decision” page (local in the demo)")


class FilaComparativa(BaseModel):
    que: str = Field(description="What is compared")
    lo_que_pediste: str = Field(description="What the client asked for")
    importancia: str
    valores: dict[str, str] = Field(description="Model name -> figure from the official sheet")
    cumple: dict[str, bool | None] = Field(description="None if it is a matter of taste and cannot be checked")


class Comparativa(BaseModel):
    modelos: list[str]
    filas: list[FilaComparativa]
    fuente: str


class FichaModelo(BaseModel):
    id: str
    nombre: str
    es_finalista: bool
    datos: dict[str, str]
    puntos_fuertes: list[str]
    fuente: str


class Escenario(BaseModel):
    cambio: str
    finalistas_antes: list[str]
    finalistas_despues: list[str]
    que_cambia: str
    recomendacion_del_experto: str | None
    aviso: str


# ---------------------------------------------------------------------------
# Tools
# ---------------------------------------------------------------------------


def _finalista(m: ModeloCoche, ficha: FichaDecision) -> Finalista:
    tabla = tabla_comparativa(ficha.criterios, [m.id], catalogo)
    comprobables = [f for f in tabla if f.cumple[m.id] is not None]
    return Finalista(
        id=m.id,
        nombre=m.nombre,
        carroceria=_(m.carroceria),
        motorizacion=_(MOTORIZACION[m.motorizacion.value]),
        precio_tarifa=_formatear(m.precio_tarifa_eur, "€"),
        cumple=_("{n} of {total}", n=sum(f.cumple[m.id] is True for f in comprobables), total=len(comprobables)),
        no_cumple=[_("{nombre}: you asked for {deseo}, it has {valor}", nombre=nombre_criterio(f.criterio), deseo=f.deseo,
                     valor=f.valores[m.id])
                   for f in comprobables if f.cumple[m.id] is False],
    )


@servidor.tool(title="My decision", annotations=LECTURA)
def mi_decision() -> MiDecision:
    """Summary of the client's decision record: what they need, their finalists,
    the expert's recommendation, the open questions and the next step.
    Use it first, before answering any question about their purchase."""
    ficha = ficha_del_cliente()
    rec = ficha.recomendacion
    texto_paso = _(SIGUIENTE_PASO[ficha.siguiente_paso.tipo][0])
    return MiDecision(
        estado=_("Reviewed by the expert") if ficha.estado != EstadoFicha.BORRADOR else _("Draft (preview)"),
        cliente=ficha.cliente.nombre,
        experto=_experto(ficha),
        fecha_llamada=ficha.fecha_llamada.isoformat(),
        necesidades=[
            Necesidad(criterio=c.criterio, nombre=nombre_criterio(c.criterio), lo_que_pediste=describir_deseo(c),
                      importancia=_(IMPORTANCIA[c.importancia.value]), tus_palabras=_(c.cita))
            for c in sorted(ficha.criterios, key=lambda c: ORDEN_IMPORTANCIA[c.importancia.value])
        ],
        finalistas=[_finalista(catalogo[m], ficha) for m in ficha.finalistas],
        recomendacion=Recomendacion(modelo=rec.modelo, nombre=catalogo[rec.modelo].nombre,
                                    por_que=_(rec.motivo), de=_experto(ficha)) if rec else None,
        dudas_pendientes=[_(d) for d in ficha.dudas_pendientes],
        siguiente_paso=texto_paso,
        pagina=f"http://127.0.0.1:8000/decision/{llamada_configurada()}",
    )


@servidor.tool(title="Compare finalists", annotations=LECTURA)
def comparar_finalistas() -> Comparativa:
    """Table of the finalists against what the client asked for, with the figures from
    the official sheets and whether each need is met."""
    ficha = ficha_del_cliente()
    nombres = {m: catalogo[m].nombre for m in ficha.finalistas}
    filas = [
        FilaComparativa(que=f.etiqueta, lo_que_pediste=f.deseo, importancia=_(IMPORTANCIA[f.importancia.value]),
                        valores={nombres[m]: v for m, v in f.valores.items()},
                        cumple={nombres[m]: v for m, v in f.cumple.items()})
        for f in tabla_comparativa(ficha.criterios, ficha.finalistas, catalogo)
    ]
    return Comparativa(modelos=list(nombres.values()), filas=filas,
                       fuente=_("Official Aurea Motors sheets (data/fichas)."))


CAMPOS_FICHA = {
    "precio_tarifa_eur": ("List price", "€"),
    "carroceria": ("Body type", ""),
    "plazas": ("Seats", ""),
    "maletero_litros": ("Boot", "l"),
    "longitud_mm": ("Length", "mm"),
    "potencia_cv": ("Power", "hp"),
    "aceleracion_0_100_s": ("0-100 km/h", "s"),
    "traccion": ("Drive", ""),
    "etiqueta_dgt": ("DGT label", ""),
    "autonomia_wltp_km": ("WLTP range", "km"),
    "autonomia_electrica_km": ("Electric range", "km"),
    "bateria_kwh": ("Battery", "kWh"),
    "carga_ac_kw": ("Home charging (AC)", "kW"),
    "carga_dc_kw": ("Fast charging (DC)", "kW"),
    "carga_dc_10_80_min": ("Fast charging 10-80%", "min"),
    "garantia_anos": ("Warranty", "years"),
    "garantia_bateria_anos": ("Battery warranty", "years"),
}


@servidor.tool(title="Model sheet", annotations=LECTURA)
def ficha_modelo(modelo: str) -> FichaModelo:
    """All the official figures of an Aurea Motors model.

    Args:
        modelo: name or id, e.g. "Terra", "Aurea Nube" or "aurea_brisa_lr".
    """
    ficha = ficha_del_cliente()
    m = _buscar_modelo(modelo)
    datos = {
        _("Powertrain"): _(MOTORIZACION[m.motorizacion.value]),
        **{_(etiqueta): _formatear(getattr(m, campo), _(unidad))
           for campo, (etiqueta, unidad) in CAMPOS_FICHA.items() if getattr(m, campo) is not None},
    }
    return FichaModelo(id=m.id, nombre=m.nombre, es_finalista=m.id in ficha.finalistas, datos=datos,
                       puntos_fuertes=[_(p) for p in m.puntos_fuertes],
                       fuente=_("Official sheet data/fichas/{id}.json", id=m.id))


@servidor.tool(title="What if I change what I need?", annotations=LECTURA)
def y_si_cambio(criterio: str, valor: str, importancia: Importancia | None = None) -> Escenario:
    """Recalculates the finalists if the client changes a need, with the same rules
    Hilo used on the call. It saves nothing and doesn't change the expert's recommendation.

    Args:
        criterio: the id from `mi_decision` (e.g. "presupuesto_eur", "plazas",
            "autonomia_km", "etiqueta_dgt") or a new one from that list.
        valor: what they need now, e.g. "<= 40000", ">= 7", ">= 500" or "0".
        importancia: alta (must-have), media (important) or baja (nice to have).
            If not given, it keeps the one it had (or media).
    """
    ficha = ficha_del_cliente()
    try:
        r = simular(ficha, catalogo, criterio, valor, importancia)
    except CriterioDesconocido as e:
        raise FichaNoDisponible(str(e)) from e
    return Escenario(**{k: v for k, v in r.items() if k in Escenario.model_fields})


def main() -> None:
    servidor.run()  # stdio


if __name__ == "__main__":
    main()
