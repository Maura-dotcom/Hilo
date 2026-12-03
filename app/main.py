"""API web de Hilo (FastAPI).

Arranca en local con:  uv run uvicorn app.main:app --reload

- Panel del experto:   http://127.0.0.1:8000/panel/llamada_01
- Página del cliente:  http://127.0.0.1:8000/decision/llamada_01
"""

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import BaseModel, Field, ValidationError

from hilo import almacen
from hilo.borrador import crear_borrador, ficha_actual, finalistas_por_momento
from hilo.catalogo import cargar_catalogo
from hilo.comparativa import describir_deseo
from hilo.modelos import EstadoFicha, FichaDecision, ModeloCoche
from hilo.pagina import NOMBRES, entorno, generar_html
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
        "enviada": ficha.estado != EstadoFicha.BORRADOR,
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
def tu_decision(llamada: str) -> str:
    _comprobar_llamada(llamada)
    return generar_html(ficha_actual(llamada), catalogo)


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
    return RedirectResponse(f"/panel/{llamada}", status_code=303)
