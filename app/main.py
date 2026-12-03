"""Hilo web API (FastAPI).

Run it locally with:  uv run uvicorn app.main:app --reload

- Advisor panel:   http://127.0.0.1:8000/panel/llamada_01
- Client page:     http://127.0.0.1:8000/decision/llamada_01

English by default; ``?lang=es`` switches to Spanish and is remembered in a cookie.
"""

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ValidationError

from hilo import almacen, reservas
from hilo.borrador import crear_borrador, ficha_actual, finalistas_por_momento
from hilo.catalogo import cargar_catalogo
from hilo.comparativa import describir_deseo
from hilo.escenarios import CriterioDesconocido, simular
from hilo.idioma import COOKIE, IDIOMAS, _, elegir, idioma, restaurar, usar
from hilo.modelos import EstadoFicha, FichaDecision, ModeloCoche
from hilo.pagina import entorno, generar_html, nombre_criterio
from hilo.preguntas import responder_desde_ficha
from hilo.transcripcion import leer, llamadas_disponibles, parsear
from hilo.voces import DIR_VOCES, url_voz

app = FastAPI(
    title="Hilo",
    description="A video call with an expert, turned into a decision page.",
    version="0.2.0",
)

catalogo = cargar_catalogo()

# The AI voices of the demo calls (see hilo/voces.py). Without the folder, the calls just play silently.
DIR_VOCES.mkdir(parents=True, exist_ok=True)
app.mount("/voces", StaticFiles(directory=DIR_VOCES), name="voces")


@app.middleware("http")
async def idioma_de_la_peticion(request: Request, call_next):
    """English by default; ``?lang=es`` switches language and a cookie remembers it."""
    pedido = request.query_params.get("lang")
    token = usar(pedido if pedido in IDIOMAS else elegir(request.cookies.get(COOKIE)))
    try:
        respuesta = await call_next(request)
    finally:
        restaurar(token)
    if pedido in IDIOMAS:
        respuesta.set_cookie(COOKIE, pedido, max_age=60 * 60 * 24 * 365, samesite="lax")
    return respuesta


def _borrador_traducido(borrador: FichaDecision) -> dict:
    """The draft for the panel, with the call's content in the current language."""
    datos = borrador.model_dump(mode="json")
    for c in datos["criterios"]:
        c["cita"] = _(c["cita"])
    datos["dudas_pendientes"] = [_(d) for d in datos["dudas_pendientes"]]
    for clip in datos["clips"]:
        clip["tema"] = _(clip["tema"])
    if datos.get("recomendacion"):
        datos["recomendacion"]["motivo"] = _(datos["recomendacion"]["motivo"])
    return datos


def _comprobar_llamada(llamada: str) -> None:
    if llamada not in llamadas_disponibles():
        raise HTTPException(status_code=404, detail=_("Call not found"))


def _resumen_llamada(llamada: str) -> dict:
    """Data for each call's card on the home page."""
    texto = leer(llamada)
    caso = next((l.split(":", 1)[1].strip() for l in texto.splitlines() if l.startswith("# Caso")), "")
    ficha = ficha_actual(llamada)
    return {
        "llamada": llamada,
        "cliente": ficha.cliente.nombre,
        "experto": ficha.experto.replace("_", " ").title(),
        "fecha": ficha.fecha_llamada,
        "caso": _(caso) if caso else _("The typical case: they can't make up their mind."),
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
        raise HTTPException(status_code=404, detail=_("Model not found"))
    return catalogo[modelo_id]


# --- Client page ---------------------------------------------------------------


@app.get("/decision/{llamada}", response_class=HTMLResponse)
def tu_decision(llamada: str, invitado: bool = False) -> str:
    """``?invitado=1`` is the link the client shares with their family so they can vote."""
    _comprobar_llamada(llamada)
    ficha = ficha_actual(llamada)
    return generar_html(ficha, catalogo, preguntas=almacen.listar_preguntas(llamada), llamada=llamada,
                        solicitud=_solicitud(llamada), dias=reservas.dias_disponibles(ficha),
                        lineas=parsear(leer(llamada)), votos=almacen.listar_votos(llamada),
                        decision=almacen.cargar_decision(llamada), invitado=invitado)


# --- Advisor panel ---------------------------------------------------------------


@app.get("/panel/{llamada}", response_class=HTMLResponse)
def panel(llamada: str) -> str:
    _comprobar_llamada(llamada)
    return entorno.get_template("panel_experto.html").render(llamada=llamada)


@app.get("/api/panel/{llamada}")
def datos_panel(llamada: str) -> dict:
    """Everything the panel needs to "replay" the call, in the current language."""
    _comprobar_llamada(llamada)
    borrador = crear_borrador(llamada)
    guardada = almacen.cargar(llamada)
    return {
        "llamada": llamada,
        "lineas": [{**l.__dict__, "texto": _(l.texto), "audio": url_voz(llamada, idioma(), i)}
                   for i, l in enumerate(parsear(leer(llamada)))],
        "criterios": [
            {**c.model_dump(mode="json"), "cita": _(c.cita),
             "nombre": nombre_criterio(c.criterio),
             "deseo": describir_deseo(c)}
            for c in borrador.criterios
        ],
        "finalistas_por_momento": finalistas_por_momento(borrador.criterios),
        "borrador": _borrador_traducido(borrador),
        "estado": (guardada or borrador).estado.value,
        "modelos": {m.id: {"nombre": m.nombre, "precio": m.precio_tarifa_eur, "plazas": m.plazas,
                           "autonomia": m.autonomia_wltp_km} for m in catalogo.values()},
    }


class Aprobacion(BaseModel):
    """What the advisor reviews and confirms before sending the page."""

    recomendado: str
    motivo: str = Field(min_length=1)
    dudas_pendientes: list[str] = Field(default_factory=list)


@app.post("/api/fichas/{llamada}/aprobar")
def aprobar(llamada: str, datos: Aprobacion) -> dict:
    """The advisor approves with one click: the record goes to "approved" and then "sent"."""
    _comprobar_llamada(llamada)
    guardada = almacen.cargar(llamada)
    if guardada and guardada.estado != EstadoFicha.BORRADOR:
        raise HTTPException(status_code=409, detail=_("This page is already approved"))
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
    """Deletes the saved record to replay the demo from scratch."""
    _comprobar_llamada(llamada)
    almacen.borrar(llamada)
    almacen.borrar_preguntas(llamada)
    almacen.borrar_solicitud(llamada)
    almacen.borrar_votos(llamada)
    almacen.borrar_decision(llamada)
    return RedirectResponse(f"/panel/{llamada}", status_code=303)


# --- Client questions to the advisor ----------------------------------------------


class Pregunta(BaseModel):
    texto: str = Field(min_length=1, max_length=1000)


@app.get("/api/preguntas/{llamada}")
def ver_preguntas(llamada: str) -> list[dict]:
    _comprobar_llamada(llamada)
    return almacen.listar_preguntas(llamada)


@app.post("/api/preguntas/{llamada}", status_code=201)
def preguntar(llamada: str, pregunta: Pregunta) -> dict:
    """The client asks from "Your decision".

    If the answer is on the official sheets, Hilo answers right away (no API).
    The question always reaches the expert's panel.
    """
    _comprobar_llamada(llamada)
    texto = pregunta.texto.strip()
    if not texto:
        raise HTTPException(status_code=422, detail=_("Write your question"))
    respuesta = responder_desde_ficha(texto, ficha_actual(llamada), catalogo)
    return almacen.guardar_pregunta(llamada, texto, respuesta)


@app.post("/api/preguntas/{llamada}/{pregunta_id}/responder")
def responder(llamada: str, pregunta_id: int, respuesta: Pregunta) -> dict:
    """The advisor answers from their panel."""
    _comprobar_llamada(llamada)
    guardada = almacen.responder_pregunta(llamada, pregunta_id, respuesta.texto.strip())
    if guardada is None:
        raise HTTPException(status_code=404, detail=_("Question not found"))
    return guardada


# --- Next step: book a test drive, ask for a quote or talk again --------------------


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
    """The client requests the next step; the advisor gets it in their panel."""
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
    """The advisor confirms from their panel."""
    _comprobar_llamada(llamada)
    if almacen.cargar_solicitud(llamada) is None:
        raise HTTPException(status_code=404, detail=_("The client hasn't requested anything yet"))
    almacen.confirmar_solicitud(llamada, (datos.nota or "").strip())
    return _solicitud(llamada)


# --- "What if…?" ---------------------------------------------------------------------


class YSi(BaseModel):
    criterio: str
    valor: str = Field(min_length=1, max_length=40)


@app.post("/api/y_si/{llamada}")
def y_si(llamada: str, datos: YSi) -> dict:
    """Simulates a change in one need with the same rules as the call. Saves nothing."""
    _comprobar_llamada(llamada)
    try:
        return simular(ficha_actual(llamada), catalogo, datos.criterio, datos.valor)
    except (CriterioDesconocido, ValidationError) as e:
        raise HTTPException(status_code=422, detail=str(e)) from e


# --- Decide as a family ------------------------------------------------------------


class Voto(BaseModel):
    nombre: str = Field(min_length=1, max_length=40)
    modelo: str
    comentario: str | None = Field(default=None, max_length=400)


def _es_finalista(llamada: str, modelo: str) -> None:
    if modelo not in ficha_actual(llamada).finalistas:
        raise HTTPException(status_code=422, detail=_("Choose one of the finalists"))


@app.get("/api/familia/{llamada}")
def ver_votos(llamada: str) -> list[dict]:
    _comprobar_llamada(llamada)
    return almacen.listar_votos(llamada)


@app.post("/api/familia/{llamada}", status_code=201)
def votar(llamada: str, voto: Voto) -> list[dict]:
    """Each family member picks a favourite and leaves a comment. One vote per name."""
    _comprobar_llamada(llamada)
    nombre = voto.nombre.strip()
    if not nombre:
        raise HTTPException(status_code=422, detail=_("Write your name"))
    _es_finalista(llamada, voto.modelo)
    return almacen.guardar_voto(llamada, nombre, voto.modelo, (voto.comentario or "").strip())


# --- "I've decided" -----------------------------------------------------------------


class Eleccion(BaseModel):
    modelo: str
    comentario: str | None = Field(default=None, max_length=400)


@app.get("/api/decision/{llamada}")
def ver_decision(llamada: str) -> dict | None:
    _comprobar_llamada(llamada)
    return almacen.cargar_decision(llamada)


@app.post("/api/decision/{llamada}", status_code=201)
def decidir(llamada: str, eleccion: Eleccion) -> dict:
    """The client closes their page with their choice; the advisor sees it and prepares the offer."""
    _comprobar_llamada(llamada)
    _es_finalista(llamada, eleccion.modelo)
    return almacen.guardar_decision(llamada, eleccion.modelo, (eleccion.comentario or "").strip())


@app.delete("/api/decision/{llamada}", status_code=204)
def cambiar_de_opinion(llamada: str) -> None:
    _comprobar_llamada(llamada)
    almacen.borrar_decision(llamada)
