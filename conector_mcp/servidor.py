"""Conector MCP de Hilo: el asistente de IA del cliente consulta «Tu decisión».

Cada conector es personal: sirve la ficha de UNA llamada (``HILO_LLAMADA``,
por defecto ``llamada_01``), igual que la página «Tu decisión» es de un solo
cliente. El asistente no puede ver las fichas de otras personas.

Reglas de Hilo que el conector respeta:

- Solo enseña fichas que el experto ya aprobó. Para probar antes de aprobar,
  pon ``HILO_MCP_VISTA_PREVIA=1``: el borrador se marca como tal.
- Todas las cifras salen de las fichas de producto (``data/fichas``). Ninguna
  herramienta llama a un modelo de lenguaje, así que tampoco gasta API.
- La recomendación es del experto. «¿Y si cambio…?» recalcula los finalistas
  con las mismas reglas, pero no cambia la recomendación.

Arranque (stdio, para Claude escritorio):  python conector_mcp/servidor.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

if __package__ in (None, ""):  # ejecutado como script: añade la raíz del repo
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import BaseModel, Field

from hilo import almacen
from hilo.borrador import crear_borrador
from hilo.catalogo import cargar_catalogo
from hilo.comparativa import _formatear, describir_deseo, elegir_finalistas, puntuar, tabla_comparativa
from hilo.modelos import Criterio, EstadoFicha, FichaDecision, Importancia, ModeloCoche
from hilo.pagina import IMPORTANCIA, MOTORIZACION, NOMBRES, ORDEN_IMPORTANCIA, SIGUIENTE_PASO, nombre_criterio
from hilo.transcripcion import llamadas_disponibles

INSTRUCCIONES = """\
Eres el asistente personal de un cliente que está decidiendo qué coche comprar después
de una videollamada con un experto de Aurea Motors (marca ficticia de un prototipo).
Estas herramientas leen su ficha de decisión, revisada por el experto.

- Usa solo las cifras que devuelven las herramientas. Si un dato no está, dilo; no lo estimes.
- La recomendación es del experto. Puedes explicarla, pero no la cambies por tu cuenta.
- Si el cliente cambia de idea sobre lo que necesita, usa `y_si_cambio` y sugiérele
  comentarlo con su experto.
- Responde en el idioma del cliente, con frases cortas.
"""

LECTURA = ToolAnnotations(read_only_hint=True, idempotent_hint=True, open_world_hint=False)

servidor = MCPServer(name="hilo", title="Hilo · Tu decisión", instructions=INSTRUCCIONES, version="0.1.0")
catalogo = cargar_catalogo()


class FichaNoDisponible(ToolError):
    """Error previsto: el asistente recibe el mensaje tal cual y se lo explica al cliente."""


# ---------------------------------------------------------------------------
# Qué ficha ve este conector
# ---------------------------------------------------------------------------


def llamada_configurada() -> str:
    llamada = os.environ.get("HILO_LLAMADA", "llamada_01")
    if llamada not in llamadas_disponibles():
        raise FichaNoDisponible(f"La llamada «{llamada}» no existe. Revisa HILO_LLAMADA.")
    return llamada


def vista_previa() -> bool:
    return os.environ.get("HILO_MCP_VISTA_PREVIA", "").strip().lower() in ("1", "true", "si", "sí")


def ficha_del_cliente() -> FichaDecision:
    """La ficha aprobada por el experto (o el borrador, solo en vista previa)."""
    llamada = llamada_configurada()
    ficha = almacen.cargar(llamada)
    if ficha is not None and ficha.estado != EstadoFicha.BORRADOR:
        return ficha
    if vista_previa():
        return ficha or crear_borrador(llamada)
    raise FichaNoDisponible(
        "Tu experto todavía no ha revisado tu ficha de decisión, así que aún no puedo enseñártela. "
        "En la demo: abre el panel del experto, termina la llamada y pulsa «Aprobar y enviar»."
    )


def _experto(ficha: FichaDecision) -> str:
    return ficha.experto.replace("_", " ").title()


def _buscar_modelo(texto: str) -> ModeloCoche:
    clave = texto.strip().lower()
    for m in catalogo.values():
        if clave in (m.id, m.nombre.lower(), m.nombre.lower().removeprefix("aurea ")):
            return m
    parecidos = [m for m in catalogo.values() if clave and clave in m.nombre.lower()]
    if len(parecidos) == 1:  # «Terra» -> Aurea Terra PHEV
        return parecidos[0]
    nombres = ", ".join(m.nombre for m in catalogo.values())
    raise FichaNoDisponible(f"No conozco el modelo «{texto}». Los modelos son: {nombres}.")


# ---------------------------------------------------------------------------
# Respuestas (con esquema, para que el asistente las lea sin adivinar)
# ---------------------------------------------------------------------------


class Necesidad(BaseModel):
    criterio: str = Field(description="Identificador del criterio, para usarlo en y_si_cambio")
    nombre: str
    lo_que_pediste: str
    importancia: str = Field(description="Imprescindible, Importante o A tener en cuenta")
    tus_palabras: str | None = Field(None, description="Frase literal del cliente en la llamada")


class Finalista(BaseModel):
    id: str
    nombre: str
    carroceria: str
    motorizacion: str
    precio_tarifa: str
    cumple: str = Field(description="Cuántas de tus necesidades comprobables cumple, p. ej. «3 de 4»")
    no_cumple: list[str]


class Recomendacion(BaseModel):
    modelo: str
    nombre: str
    por_que: str = Field(description="El motivo con las palabras del experto")
    de: str


class MiDecision(BaseModel):
    estado: str = Field(description="«Revisada por el experto» o «Borrador (vista previa)»")
    cliente: str
    experto: str
    fecha_llamada: str
    necesidades: list[Necesidad]
    finalistas: list[Finalista]
    recomendacion: Recomendacion | None
    dudas_pendientes: list[str]
    siguiente_paso: str
    pagina: str = Field(description="Enlace a la página «Tu decisión» (en la demo, en local)")


class FilaComparativa(BaseModel):
    que: str
    lo_que_pediste: str
    importancia: str
    valores: dict[str, str] = Field(description="Nombre del modelo -> dato de la ficha oficial")
    cumple: dict[str, bool | None] = Field(description="None si depende de gustos y no se puede comprobar")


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
# Herramientas
# ---------------------------------------------------------------------------


def _finalista(m: ModeloCoche, ficha: FichaDecision) -> Finalista:
    tabla = tabla_comparativa(ficha.criterios, [m.id], catalogo)
    comprobables = [f for f in tabla if f.cumple[m.id] is not None]
    return Finalista(
        id=m.id,
        nombre=m.nombre,
        carroceria=m.carroceria,
        motorizacion=MOTORIZACION[m.motorizacion.value],
        precio_tarifa=_formatear(m.precio_tarifa_eur, "€"),
        cumple=f"{sum(f.cumple[m.id] is True for f in comprobables)} de {len(comprobables)}",
        no_cumple=[f"{nombre_criterio(f.criterio)}: pediste {f.deseo}, tiene {f.valores[m.id]}"
                   for f in comprobables if f.cumple[m.id] is False],
    )


@servidor.tool(title="Mi decisión", annotations=LECTURA)
def mi_decision() -> MiDecision:
    """Resumen de la ficha de decisión del cliente: lo que necesita, sus finalistas,
    la recomendación del experto, las dudas pendientes y el siguiente paso.
    Úsala primero, antes de responder cualquier pregunta sobre su compra."""
    ficha = ficha_del_cliente()
    rec = ficha.recomendacion
    texto_paso, _ = SIGUIENTE_PASO[ficha.siguiente_paso.tipo]
    return MiDecision(
        estado="Revisada por el experto" if ficha.estado != EstadoFicha.BORRADOR else "Borrador (vista previa)",
        cliente=ficha.cliente.nombre,
        experto=_experto(ficha),
        fecha_llamada=ficha.fecha_llamada.isoformat(),
        necesidades=[
            Necesidad(criterio=c.criterio, nombre=nombre_criterio(c.criterio), lo_que_pediste=describir_deseo(c),
                      importancia=IMPORTANCIA[c.importancia.value], tus_palabras=c.cita)
            for c in sorted(ficha.criterios, key=lambda c: ORDEN_IMPORTANCIA[c.importancia.value])
        ],
        finalistas=[_finalista(catalogo[m], ficha) for m in ficha.finalistas],
        recomendacion=Recomendacion(modelo=rec.modelo, nombre=catalogo[rec.modelo].nombre,
                                    por_que=rec.motivo, de=_experto(ficha)) if rec else None,
        dudas_pendientes=ficha.dudas_pendientes,
        siguiente_paso=texto_paso,
        pagina=f"http://127.0.0.1:8000/decision/{llamada_configurada()}",
    )


@servidor.tool(title="Comparar finalistas", annotations=LECTURA)
def comparar_finalistas() -> Comparativa:
    """Tabla de los finalistas frente a lo que pidió el cliente, con los datos de las
    fichas oficiales y si cumple cada necesidad."""
    ficha = ficha_del_cliente()
    nombres = {m: catalogo[m].nombre for m in ficha.finalistas}
    filas = [
        FilaComparativa(que=f.etiqueta, lo_que_pediste=f.deseo, importancia=IMPORTANCIA[f.importancia.value],
                        valores={nombres[m]: v for m, v in f.valores.items()},
                        cumple={nombres[m]: v for m, v in f.cumple.items()})
        for f in tabla_comparativa(ficha.criterios, ficha.finalistas, catalogo)
    ]
    return Comparativa(modelos=list(nombres.values()), filas=filas,
                       fuente="Fichas oficiales de Aurea Motors (data/fichas).")


CAMPOS_FICHA = {
    "precio_tarifa_eur": ("Precio de tarifa", "€"),
    "carroceria": ("Carrocería", ""),
    "plazas": ("Plazas", ""),
    "maletero_litros": ("Maletero", "l"),
    "longitud_mm": ("Longitud", "mm"),
    "potencia_cv": ("Potencia", "CV"),
    "aceleracion_0_100_s": ("0-100 km/h", "s"),
    "traccion": ("Tracción", ""),
    "etiqueta_dgt": ("Etiqueta DGT", ""),
    "autonomia_wltp_km": ("Autonomía WLTP", "km"),
    "autonomia_electrica_km": ("Autonomía en eléctrico", "km"),
    "bateria_kwh": ("Batería", "kWh"),
    "carga_ac_kw": ("Carga en casa (AC)", "kW"),
    "carga_dc_kw": ("Carga rápida (DC)", "kW"),
    "carga_dc_10_80_min": ("Carga rápida 10-80%", "min"),
    "garantia_anos": ("Garantía", "años"),
    "garantia_bateria_anos": ("Garantía de la batería", "años"),
}


@servidor.tool(title="Ficha de un modelo", annotations=LECTURA)
def ficha_modelo(modelo: str) -> FichaModelo:
    """Todos los datos oficiales de un modelo de Aurea Motors.

    Args:
        modelo: nombre o identificador, p. ej. «Terra», «Aurea Nube» o «aurea_brisa_lr».
    """
    ficha = ficha_del_cliente()
    m = _buscar_modelo(modelo)
    datos = {
        "Motorización": MOTORIZACION[m.motorizacion.value],
        **{etiqueta: _formatear(getattr(m, campo), unidad)
           for campo, (etiqueta, unidad) in CAMPOS_FICHA.items() if getattr(m, campo) is not None},
    }
    return FichaModelo(id=m.id, nombre=m.nombre, es_finalista=m.id in ficha.finalistas, datos=datos,
                       puntos_fuertes=m.puntos_fuertes, fuente=f"Ficha oficial data/fichas/{m.id}.json")


@servidor.tool(title="¿Y si cambio lo que necesito?", annotations=LECTURA)
def y_si_cambio(criterio: str, valor: str, importancia: Importancia | None = None) -> Escenario:
    """Recalcula los finalistas si el cliente cambia una necesidad, con las mismas reglas
    que usó Hilo en la llamada. No guarda nada ni cambia la recomendación del experto.

    Args:
        criterio: el identificador de `mi_decision` (p. ej. «presupuesto_eur», «plazas»,
            «autonomia_km», «etiqueta_dgt») o uno nuevo de esa lista.
        valor: lo que necesita ahora, p. ej. «<= 40000», «>= 7», «>= 500» o «0».
        importancia: alta, media o baja. Si no se indica, se mantiene la que tenía (o media).
    """
    ficha = ficha_del_cliente()
    if criterio not in NOMBRES:
        validos = ", ".join(NOMBRES)
        raise FichaNoDisponible(f"No sé comprobar «{criterio}». Los criterios son: {validos}.")
    anterior = next((c for c in ficha.criterios if c.criterio == criterio), None)
    nuevo = Criterio(criterio=criterio, valor=valor, momento="00:00",
                     importancia=importancia or (anterior.importancia if anterior else Importancia.MEDIA))
    criterios = [c for c in ficha.criterios if c.criterio != criterio] + [nuevo]
    antes, despues = ficha.finalistas, elegir_finalistas(criterios, catalogo)
    nombre = lambda ids: [catalogo[m].nombre for m in ids]  # noqa: E731

    entran = [catalogo[m].nombre for m in despues if m not in antes]
    salen = [m for m in antes if m not in despues]
    partes = []
    if entran:
        partes.append("Entra " + " y ".join(entran) + ".")
    for m in salen:
        motivos = [nombre_criterio(c) for c in puntuar(catalogo[m], criterios).falla]
        partes.append(f"Sale {catalogo[m].nombre}" + (f" (no cumple: {', '.join(motivos)})." if motivos else "."))
    rec = ficha.recomendacion
    if rec and rec.modelo not in despues:
        partes.append(f"La recomendación de {_experto(ficha)} ({catalogo[rec.modelo].nombre}) ya no encajaría.")
    return Escenario(
        cambio=f"{nombre_criterio(criterio)}: "
               + (f"antes {describir_deseo(anterior)}, ahora " if anterior else "nuevo, ")
               + describir_deseo(nuevo),
        finalistas_antes=nombre(antes),
        finalistas_despues=nombre(despues),
        que_cambia=" ".join(partes) or "Los finalistas no cambian.",
        recomendacion_del_experto=catalogo[rec.modelo].nombre if rec else None,
        aviso=f"Es una simulación con reglas: no cambia tu ficha. Coméntalo con {_experto(ficha)} si lo ves claro.",
    )


def main() -> None:
    servidor.run()  # stdio


if __name__ == "__main__":
    main()
