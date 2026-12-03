"""Builds the "Your decision" page from a decision record.

Usage:
    uv run python -m hilo.pagina llamada_01   # writes salida/tu_decision_llamada_01.html
"""

from __future__ import annotations

import base64
import json
import sys
from functools import lru_cache

from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup

from hilo.catalogo import RAIZ, cargar_catalogo, comprobar_contra_catalogo
from hilo.comparativa import describir_deseo, tabla_comparativa
from hilo.idioma import (
    IDIOMAS,
    _,
    comillas,
    dia_corto,
    euros,
    fecha_larga,
    idioma,
    miles,
)
from hilo.modelos import FichaDecision, ModeloCoche
from hilo.reservas import HORAS, PIDE, TITULO

DIR_PLANTILLAS = RAIZ / "app" / "templates"
DIR_FICHAS_DECISION = RAIZ / "data" / "evaluacion"
DIR_SALIDA = RAIZ / "salida"

# Texts in English; ``_()`` translates them when they are shown (see hilo/idioma.py).
NOMBRES = {
    "presupuesto_eur": "Budget",
    "plazas": "Seats",
    "autonomia_km": "Range",
    "carga": "Where to charge",
    "maletero": "Boot",
    "km_diarios": "Daily use",
    "facil_de_aparcar": "Parking",
    "posicion_conduccion": "Driving position",
    "etiqueta_dgt": "DGT label",
    "traccion": "Drive",
}
IMPORTANCIA = {"alta": "Must-have", "media": "Important", "baja": "Nice to have"}
ORDEN_IMPORTANCIA = {"alta": 0, "media": 1, "baja": 2}
MOTORIZACION = {"electrico": "100% electric", "hibrido_enchufable": "Plug-in hybrid",
                "hibrido": "Hybrid", "gasolina": "Petrol"}
PASO_TRES = {"prueba_conduccion": "Test drive", "nueva_llamada": "Talk again",
             "presupuesto": "Final quote", "ninguno": "Think it over"}
SIGUIENTE_PASO = {
    "prueba_conduccion": ("A test drive, whenever suits you.", "Book a test drive"),
    "nueva_llamada": ("Talk to your advisor again.", "Talk to my advisor"),
    "presupuesto": ("A quote from the dealership with the final price.", "Ask for a quote"),
    "ninguno": ("Take your time. If anything comes up, write to us.", "Talk to my advisor"),
}


def nombre_criterio(criterio: str) -> str:
    return _(NOMBRES.get(criterio, criterio.replace("_", " ").capitalize()))


entorno = Environment(loader=FileSystemLoader(DIR_PLANTILLAS), autoescape=select_autoescape(["html"]))
entorno.globals.update(_=_, idioma=idioma, IDIOMAS=IDIOMAS, euros=euros, miles=miles, comillas=comillas)

DIR_FOTOS = RAIZ / "app" / "fotos"


@lru_cache
def fotos_css() -> Markup:
    """The photos (AI-generated, fictional) as inline CSS classes: each page carries them once
    and still works saved as a file, without a server."""
    reglas = []
    for foto in sorted(DIR_FOTOS.glob("*.jpg")):
        datos = base64.b64encode(foto.read_bytes()).decode()
        reglas.append(f".foto-{foto.stem}{{background-image:url(data:image/jpeg;base64,{datos})}}")
    return Markup("\n".join(reglas))


entorno.globals["fotos_css"] = fotos_css


def cargar_ficha(nombre: str) -> FichaDecision:
    datos = json.loads((DIR_FICHAS_DECISION / f"{nombre}.json").read_text(encoding="utf-8"))
    return FichaDecision.model_validate(datos)


def generar_html(
    ficha: FichaDecision,
    catalogo: dict[str, ModeloCoche],
    *,
    preguntas: list[dict] | None = None,
    llamada: str | None = None,
    solicitud: dict | None = None,
    dias: list | None = None,
    lineas: list | None = None,
    votos: list[dict] | None = None,
    decision: dict | None = None,
    invitado: bool = False,
) -> str:
    """The "Your decision" page. Without ``llamada`` (a standalone HTML file) there is no question form.
    With ``lineas`` (the transcript) the advisor's exact words are quoted at the key moments."""
    from hilo.checklist import checklist_prueba
    from hilo.comparativa import evaluar, puntuar
    from hilo.coste import comparar
    from hilo.escenarios import propuestas
    from hilo.novedades import novedades

    comprobar_contra_catalogo(ficha, catalogo)
    experto = ficha.experto.replace("_", " ").title()
    texto_paso, boton = (_(t) for t in SIGUIENTE_PASO[ficha.siguiente_paso.tipo])
    recomendado = ficha.recomendacion.modelo if ficha.recomendacion else None
    modelo_recomendado = catalogo[recomendado] if recomendado else None
    tabla = tabla_comparativa(ficha.criterios, ficha.finalistas, catalogo)
    resumen = {
        m: {
            "si": sum(1 for f in tabla if f.cumple[m] is True),
            "total": sum(1 for f in tabla if f.cumple[m] is not None),
        }
        for m in ficha.finalistas
    }
    ordenados = sorted(ficha.criterios, key=lambda c: ORDEN_IMPORTANCIA[c.importancia.value])
    necesidades = [
        {
            "nombre": nombre_criterio(c.criterio), "deseo": describir_deseo(c), "cita": _(c.cita), "momento": c.momento,
            "importancia": c.importancia.value, "etiqueta_importancia": _(IMPORTANCIA[c.importancia.value]),
            "cumple": evaluar(modelo_recomendado, c) if modelo_recomendado else None,
        }
        for c in ordenados
    ]
    tarjetas = []
    for m in ficha.finalistas:
        cand = puntuar(catalogo[m], ficha.criterios)
        comprobables = [c for c in ordenados if evaluar(catalogo[m], c) is not None]
        tarjetas.append({
            "modelo": catalogo[m], "es_rec": m == recomendado,
            "motorizacion": _(MOTORIZACION.get(catalogo[m].motorizacion.value, "")),
            "precio": euros(catalogo[m].precio_tarifa_eur),
            "cumple": [nombre_criterio(c.criterio) for c in comprobables if evaluar(catalogo[m], c)],
            "falla": [nombre_criterio(c) for c in cand.falla],
            "puntos_fuertes": [_(p) for p in catalogo[m].puntos_fuertes[:3]],
        })
    citas = []
    if lineas:
        for clip in ficha.clips:
            dichas = [_(l.texto) for l in lineas
                      if l.hablante.lower() == ficha.experto and clip.inicio <= l.momento <= clip.fin]
            if dichas:
                texto = " ".join(dichas)
                citas.append({"tema": _(clip.tema), "inicio": clip.inicio,
                              "texto": texto if len(texto) <= 320 else texto[:317].rsplit(" ", 1)[0] + "…"})
    if modelo_recomendado:
        r = resumen[recomendado]
        resumen_corto = _("{experto} recommends the {modelo}: it meets {si} of the {total} things you asked for "
                          "that can be measured with the official sheets.", experto=experto,
                          modelo=modelo_recomendado.nombre, si=r["si"], total=r["total"])
    else:
        resumen_corto = _("Your finalists, compared with what you told {experto}.", experto=experto)
    fecha = fecha_larga(ficha.fecha_llamada)
    texto_asistente = "\n".join([
        _("My car decision page (Aurea Motors), after my video call with {experto} on {fecha}.",
          experto=experto, fecha=fecha),
        _("What I need: {lista}.", lista="; ".join(
            f"{n['nombre']}: {n['deseo']} ({n['etiqueta_importancia'].lower()})" for n in necesidades)),
        _("Finalists: {lista}.", lista="; ".join(
            _("{modelo} ({precio}, {plazas} seats, {km} km WLTP, {litros} l boot)", modelo=t["modelo"].nombre,
              precio=t["precio"], plazas=t["modelo"].plazas, km=t["modelo"].autonomia_wltp_km,
              litros=t["modelo"].maletero_litros) for t in tarjetas)),
        (_("{experto}'s recommendation: {modelo}. “{motivo}”", experto=experto, modelo=modelo_recomendado.nombre,
           motivo=_(ficha.recomendacion.motivo)) if modelo_recomendado else ""),
        (_("Open questions: {lista}.", lista="; ".join(_(d) for d in ficha.dudas_pendientes))
         if ficha.dudas_pendientes else ""),
        _("The figures come from the official sheets. Help me decide without making up data."),
    ]).replace("\n\n", "\n").strip()
    # For the test drive: the car they asked to try, otherwise the recommended one.
    modelo_prueba = catalogo[(solicitud or {}).get("modelo") or recomendado or ficha.finalistas[0]]
    votos = votos or []
    recuento = {m: [v for v in votos if v["modelo"] == m] for m in ficha.finalistas}
    if decision and decision.get("modelo") in catalogo:
        decision = {**decision, "nombre": catalogo[decision["modelo"]].nombre,
                    "es_rec": decision["modelo"] == recomendado}
    else:
        decision = None
    if decision:
        texto_asistente += "\n" + _("I've decided: I'm going with the {modelo}.", modelo=decision["nombre"])
    return entorno.get_template("tu_decision.html").render(
        coste=comparar(ficha, catalogo),
        novedades=novedades(ficha, catalogo),
        checklist=checklist_prueba(ficha, modelo_prueba, lineas),
        modelo_prueba=modelo_prueba,
        votos=votos,
        recuento=recuento,
        decision=decision,
        invitado=invitado,
        necesidades=necesidades,
        tarjetas=tarjetas,
        citas=citas,
        resumen_corto=resumen_corto,
        texto_asistente=texto_asistente,
        escenarios=propuestas(ficha) if llamada else [],
        ficha=ficha,
        experto=experto,
        iniciales=experto[:1].upper(),
        fecha=fecha,
        criterios=[
            {
                "nombre": nombre_criterio(c.criterio),
                "deseo": describir_deseo(c),
                "texto": f"{nombre_criterio(c.criterio)}: {describir_deseo(c)}",
                "importancia": c.importancia.value,
                "etiqueta_importancia": _(IMPORTANCIA[c.importancia.value]),
            }
            for c in sorted(ficha.criterios, key=lambda c: ORDEN_IMPORTANCIA[c.importancia.value])
        ],
        finalistas=[catalogo[m] for m in ficha.finalistas],
        tabla=tabla,
        resumen=resumen,
        recomendado=recomendado,
        modelo_recomendado=modelo_recomendado,
        nombre_recomendado=modelo_recomendado.nombre if modelo_recomendado else "",
        motorizacion=_(MOTORIZACION.get(modelo_recomendado.motorizacion.value, "")) if modelo_recomendado else "",
        precio=euros(modelo_recomendado.precio_tarifa_eur) if modelo_recomendado else "",
        paso_tres=_(PASO_TRES[ficha.siguiente_paso.tipo]),
        siguiente_paso=texto_paso,
        boton_principal=boton,
        preguntas=preguntas or [],
        solicitud=solicitud,
        dias=[{"valor": d.isoformat(), "texto": dia_corto(d)} for d in (dias or [])],
        horas=HORAS,
        pide_modelo=PIDE[ficha.siguiente_paso.tipo][0],
        pide_cita=PIDE[ficha.siguiente_paso.tipo][1],
        titulo_paso=_(TITULO[ficha.siguiente_paso.tipo]),
        modelo_recomendado_id=recomendado,
        llamada=llamada,
    )

def main(argv: list[str]) -> int:
    nombres = argv or sorted(p.stem for p in DIR_FICHAS_DECISION.glob("*.json"))
    catalogo = cargar_catalogo()
    DIR_SALIDA.mkdir(exist_ok=True)
    for nombre in nombres:
        ruta = DIR_SALIDA / f"tu_decision_{nombre}.html"
        ruta.write_text(generar_html(cargar_ficha(nombre), catalogo), encoding="utf-8")
        print(f"Written {ruta.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
