"""API web de Hilo (FastAPI).

Arranca en local con:  uv run uvicorn app.main:app --reload

- Panel del experto:   http://127.0.0.1:8000/panel/llamada_01
- Página del cliente:  http://127.0.0.1:8000/decision/llamada_01
"""

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import BaseModel, Field, ValidationError

from hilo import almacen, reservas
from hilo.borrador import crear_borrador, ficha_actual, finalistas_por_momento
from hilo.catalogo import cargar_catalogo
from hilo.comparativa import describir_deseo
from hilo.escenarios import CriterioDesconocido, simular
from hilo.modelos import EstadoFicha, FichaDecision, ModeloCoche
from hilo.pagina import NOMBRES, entorno, generar_html
from hilo.preguntas import responder_desde_ficha
from hilo.transcripcion import leer, llamadas_disponibles, parsear

app = FastAPI(
    title="Hilo",
    description="La videollamada con un experto, convertida en una ficha de decisión.",
    version="0.2.0",
)

catalogo = cargar_catalogo()


def _comprobar_llamada(llamada: str) -> None:
    if llamada not in llamadas_disponibles():
        raise HTTPException(status_code=404, detail="Llamada no encontrada")


def _resumen_llamada(llamada: str) -> dict:
    """Datos para la tarjeta de cada llamada en la página de inicio."""
    texto = leer(llamada)
    caso = next((l.split(":", 1)[1].strip() for l in texto.splitlines() if l.startswith("# Caso")), "")
    ficha = ficha_actual(llamada)
    return {
        "llamada": llamada,
        "cliente": ficha.cliente.nombre,
        "experto": ficha.experto.replace("_", " ").title(),
        "fecha": ficha.fecha_llamada,
        "caso": caso or "El caso típico: no sabe cómo decidirse.",
        "finalistas": [catalogo[m].nombre for m in ficha.finalistas],
        "finalistas_ids": list(ficha.finalistas),
        "enviada": ficha.estado != EstadoFicha.BORRADOR,
        "decidido": catalogo[d["modelo"]].nombre if (d := almacen.cargar_decision(llamada)) else None,
    }


@app.get("/", response_class=HTMLResponse)
def inicio() -> str:
    return entorno.get_template("inicio.html").render(
        llamadas=[_resumen_llamada(l) for l in llamadas_disponibles()]
    )


@app.get("/modelos")
def listar_modelos() -> list[ModeloCoche]:
    return list(catalogo.values())


@app.get("/modelos/{modelo_id}")
def ver_modelo(modelo_id: str) -> ModeloCoche:
    if modelo_id not in catalogo:
        raise HTTPException(status_code=404, detail="Modelo no encontrado")
    return catalogo[modelo_id]


# --- Página del cliente ------------------------------------------------------


@app.get("/decision/{llamada}", response_class=HTMLResponse)
def tu_decision(llamada: str, invitado: bool = False) -> str:
    """``?invitado=1`` es el enlace que el cliente comparte con su familia para que vote."""
    _comprobar_llamada(llamada)
    ficha = ficha_actual(llamada)
    return generar_html(ficha, catalogo, preguntas=almacen.listar_preguntas(llamada), llamada=llamada,
                        solicitud=_solicitud(llamada), dias=reservas.dias_disponibles(ficha),
                        lineas=parsear(leer(llamada)), votos=almacen.listar_votos(llamada),
                        decision=almacen.cargar_decision(llamada), invitado=invitado)


# --- Panel del experto -------------------------------------------------------


@app.get("/panel/{llamada}", response_class=HTMLResponse)
def panel(llamada: str) -> str:
    _comprobar_llamada(llamada)
    return entorno.get_template("panel_experto.html").render(llamada=llamada)


@app.get("/api/panel/{llamada}")
def datos_panel(llamada: str) -> dict:
    """Todo lo que el panel necesita para «reproducir» la llamada."""
    _comprobar_llamada(llamada)
    borrador = crear_borrador(llamada)
    guardada = almacen.cargar(llamada)
    return {
        "llamada": llamada,
        "lineas": [l.__dict__ for l in parsear(leer(llamada))],
        "criterios": [
            {**c.model_dump(mode="json"),
             "nombre": NOMBRES.get(c.criterio, c.criterio.replace("_", " ").capitalize()),
             "deseo": describir_deseo(c)}
            for c in borrador.criterios
        ],
        "finalistas_por_momento": finalistas_por_momento(borrador.criterios),
        "borrador": borrador.model_dump(mode="json"),
        "estado": (guardada or borrador).estado.value,
        "modelos": {m.id: {"nombre": m.nombre, "precio": m.precio_tarifa_eur, "plazas": m.plazas,
                           "autonomia": m.autonomia_wltp_km} for m in catalogo.values()},
    }


class Aprobacion(BaseModel):
    """Lo que el experto revisa y confirma antes de enviar la ficha."""

    recomendado: str
    motivo: str = Field(min_length=1)
    dudas_pendientes: list[str] = Field(default_factory=list)


@app.post("/api/fichas/{llamada}/aprobar")
def aprobar(llamada: str, datos: Aprobacion) -> dict:
    """El experto aprueba con un clic: la ficha pasa a «aprobada» y luego a «enviada»."""
    _comprobar_llamada(llamada)
    guardada = almacen.cargar(llamada)
    if guardada and guardada.estado != EstadoFicha.BORRADOR:
        raise HTTPException(status_code=409, detail="Esta ficha ya está aprobada")
    borrador = guardada or crear_borrador(llamada)
    try:
        editada = FichaDecision.model_validate(
            {
                **borrador.model_dump(),
                "recomendacion": {"modelo": datos.recomendado, "motivo": datos.motivo.strip(),
                                  "autor": borrador.experto},
                "dudas_pendientes": [d.strip() for d in datos.dudas_pendientes if d.strip()],
            }
        )
        enviada = editada.aprobar().enviar()
    except (ValidationError, ValueError) as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    almacen.guardar(llamada, enviada)
    return {"estado": enviada.estado.value, "pagina_cliente": f"/decision/{llamada}"}


@app.post("/api/fichas/{llamada}/reiniciar")
def reiniciar(llamada: str) -> RedirectResponse:
    """Borra la ficha guardada para repetir la demo desde cero."""
    _comprobar_llamada(llamada)
    almacen.borrar(llamada)
    almacen.borrar_preguntas(llamada)
    almacen.borrar_solicitud(llamada)
    almacen.borrar_votos(llamada)
    almacen.borrar_decision(llamada)
    return RedirectResponse(f"/panel/{llamada}", status_code=303)


# --- Preguntas del cliente al experto ----------------------------------------


class Pregunta(BaseModel):
    texto: str = Field(min_length=1, max_length=1000)


@app.get("/api/preguntas/{llamada}")
def ver_preguntas(llamada: str) -> list[dict]:
    _comprobar_llamada(llamada)
    return almacen.listar_preguntas(llamada)


@app.post("/api/preguntas/{llamada}", status_code=201)
def preguntar(llamada: str, pregunta: Pregunta) -> dict:
    """El cliente pregunta desde «Tu decisión».

    Si la respuesta está en las fichas oficiales, Hilo contesta al momento (sin API).
    La pregunta llega siempre al panel del experto.
    """
    _comprobar_llamada(llamada)
    texto = pregunta.texto.strip()
    if not texto:
        raise HTTPException(status_code=422, detail="Escribe tu pregunta")
    respuesta = responder_desde_ficha(texto, ficha_actual(llamada), catalogo)
    return almacen.guardar_pregunta(llamada, texto, respuesta)


@app.post("/api/preguntas/{llamada}/{pregunta_id}/responder")
def responder(llamada: str, pregunta_id: int, respuesta: Pregunta) -> dict:
    """El experto contesta desde su panel."""
    _comprobar_llamada(llamada)
    guardada = almacen.responder_pregunta(llamada, pregunta_id, respuesta.texto.strip())
    if guardada is None:
        raise HTTPException(status_code=404, detail="Pregunta no encontrada")
    return guardada


# --- Siguiente paso: reservar prueba, pedir presupuesto o volver a hablar ------


def _solicitud(llamada: str) -> dict | None:
    s = almacen.cargar_solicitud(llamada)
    if s:
        s["resumen"] = reservas.describir(s, catalogo)
        s["titulo"] = reservas.TITULO[s["tipo"]]
    return s


class Solicitud(BaseModel):
    modelo: str | None = None
    fecha: str | None = None
    hora: str | None = None


class Confirmacion(BaseModel):
    nota: str | None = Field(default=None, max_length=500)


@app.get("/api/solicitud/{llamada}")
def ver_solicitud(llamada: str) -> dict | None:
    _comprobar_llamada(llamada)
    return _solicitud(llamada)


@app.post("/api/solicitud/{llamada}", status_code=201)
def solicitar(llamada: str, datos: Solicitud) -> dict:
    """El cliente pide el siguiente paso; le llega al experto en su panel."""
    _comprobar_llamada(llamada)
    ficha = ficha_actual(llamada)
    try:
        modelo, fecha, hora = reservas.validar(ficha, datos.modelo, datos.fecha, datos.hora)
    except reservas.SolicitudNoValida as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    almacen.guardar_solicitud(llamada, ficha.siguiente_paso.tipo, modelo, fecha, hora)
    return _solicitud(llamada)


@app.post("/api/solicitud/{llamada}/confirmar")
def confirmar(llamada: str, datos: Confirmacion) -> dict:
    """El experto confirma desde su panel."""
    _comprobar_llamada(llamada)
    if almacen.cargar_solicitud(llamada) is None:
        raise HTTPException(status_code=404, detail="El cliente aún no ha pedido nada")
    almacen.confirmar_solicitud(llamada, (datos.nota or "").strip())
    return _solicitud(llamada)


# --- «¿Y si…?» -----------------------------------------------------------------


class YSi(BaseModel):
    criterio: str
    valor: str = Field(min_length=1, max_length=40)


@app.post("/api/y_si/{llamada}")
def y_si(llamada: str, datos: YSi) -> dict:
    """Simula un cambio en una necesidad con las mismas reglas de la llamada. No guarda nada."""
    _comprobar_llamada(llamada)
    try:
        return simular(ficha_actual(llamada), catalogo, datos.criterio, datos.valor)
    except (CriterioDesconocido, ValidationError) as e:
        raise HTTPException(status_code=422, detail=str(e)) from e


# --- Decidir en familia ----------------------------------------------------------


class Voto(BaseModel):
    nombre: str = Field(min_length=1, max_length=40)
    modelo: str
    comentario: str | None = Field(default=None, max_length=400)


def _es_finalista(llamada: str, modelo: str) -> None:
    if modelo not in ficha_actual(llamada).finalistas:
        raise HTTPException(status_code=422, detail="Elige uno de los finalistas")


@app.get("/api/familia/{llamada}")
def ver_votos(llamada: str) -> list[dict]:
    _comprobar_llamada(llamada)
    return almacen.listar_votos(llamada)


@app.post("/api/familia/{llamada}", status_code=201)
def votar(llamada: str, voto: Voto) -> list[dict]:
    """Cada persona de la familia elige su favorito y deja un comentario. Un voto por nombre."""
    _comprobar_llamada(llamada)
    nombre = voto.nombre.strip()
    if not nombre:
        raise HTTPException(status_code=422, detail="Escribe tu nombre")
    _es_finalista(llamada, voto.modelo)
    return almacen.guardar_voto(llamada, nombre, voto.modelo, (voto.comentario or "").strip())


# --- «Ya he decidido» ------------------------------------------------------------


class Eleccion(BaseModel):
    modelo: str
    comentario: str | None = Field(default=None, max_length=400)


@app.get("/api/decision/{llamada}")
def ver_decision(llamada: str) -> dict | None:
    _comprobar_llamada(llamada)
    return almacen.cargar_decision(llamada)


@app.post("/api/decision/{llamada}", status_code=201)
def decidir(llamada: str, eleccion: Eleccion) -> dict:
    """El cliente cierra su ficha con su elección; el experto lo ve y prepara la oferta."""
    _comprobar_llamada(llamada)
    _es_finalista(llamada, eleccion.modelo)
    return almacen.guardar_decision(llamada, eleccion.modelo, (eleccion.comentario or "").strip())


@app.delete("/api/decision/{llamada}", status_code=204)
def cambiar_de_opinion(llamada: str) -> None:
    _comprobar_llamada(llamada)
    almacen.borrar_decision(llamada)
