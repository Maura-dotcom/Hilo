"""Genera la página «Tu decisión» a partir de una ficha de decisión.

Uso:
    uv run python -m hilo.pagina llamada_01   # escribe salida/tu_decision_llamada_01.html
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
from hilo.modelos import FichaDecision, ModeloCoche
from hilo.reservas import HORAS, PIDE, TITULO, dia_corto

DIR_PLANTILLAS = RAIZ / "app" / "templates"
DIR_FICHAS_DECISION = RAIZ / "data" / "evaluacion"
DIR_SALIDA = RAIZ / "salida"

NOMBRES = {
    "presupuesto_eur": "Presupuesto",
    "plazas": "Plazas",
    "autonomia_km": "Autonomía",
    "carga": "Dónde cargar",
    "maletero": "Maletero",
    "km_diarios": "Uso diario",
    "facil_de_aparcar": "Aparcar",
    "posicion_conduccion": "Posición al volante",
    "etiqueta_dgt": "Etiqueta DGT",
    "traccion": "Tracción",
}
IMPORTANCIA = {"alta": "Imprescindible", "media": "Importante", "baja": "A tener en cuenta"}
ORDEN_IMPORTANCIA = {"alta": 0, "media": 1, "baja": 2}
MOTORIZACION = {"electrico": "100% eléctrico", "hibrido_enchufable": "Híbrido enchufable",
                "hibrido": "Híbrido", "gasolina": "Gasolina"}
PASO_TRES = {"prueba_conduccion": "Prueba de conducción", "nueva_llamada": "Volver a hablar",
             "presupuesto": "Presupuesto final", "ninguno": "Pensarlo con calma"}
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
         "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
SIGUIENTE_PASO = {
    "prueba_conduccion": ("Una prueba de conducción, cuando te venga bien.", "Reservar prueba"),
    "nueva_llamada": ("Volver a hablar con tu experto.", "Hablar con mi experto"),
    "presupuesto": ("Un presupuesto del concesionario con el precio final.", "Pedir presupuesto"),
    "ninguno": ("Tómate tu tiempo. Si te surge algo, escríbenos.", "Hablar con mi experto"),
}

def nombre_criterio(criterio: str) -> str:
    return NOMBRES.get(criterio, criterio.replace("_", " ").capitalize())


entorno = Environment(loader=FileSystemLoader(DIR_PLANTILLAS), autoescape=select_autoescape(["html"]))

DIR_FOTOS = RAIZ / "app" / "fotos"


@lru_cache
def fotos_css() -> Markup:
    """Las fotos (generadas con IA, ficticias) como clases CSS en línea: cada página las lleva una sola vez
    y funciona también guardada como archivo, sin servidor."""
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
    """La página «Tu decisión». Sin ``llamada`` (HTML suelto) no hay formulario de preguntas.
    Con ``lineas`` (la transcripción) se citan las palabras literales del experto en los momentos clave."""
    from hilo.checklist import checklist_prueba
    from hilo.comparativa import evaluar, puntuar
    from hilo.coste import comparar
    from hilo.escenarios import propuestas
    from hilo.novedades import novedades

    comprobar_contra_catalogo(ficha, catalogo)
    experto = ficha.experto.replace("_", " ").title()
    texto_paso, boton = SIGUIENTE_PASO[ficha.siguiente_paso.tipo]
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
            "nombre": nombre_criterio(c.criterio), "deseo": describir_deseo(c), "cita": c.cita, "momento": c.momento,
            "importancia": c.importancia.value, "etiqueta_importancia": IMPORTANCIA[c.importancia.value],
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
            "motorizacion": MOTORIZACION.get(catalogo[m].motorizacion.value, ""),
            "precio": f"{catalogo[m].precio_tarifa_eur:,} €".replace(",", "."),
            "cumple": [nombre_criterio(c.criterio) for c in comprobables if evaluar(catalogo[m], c)],
            "falla": [nombre_criterio(c) for c in cand.falla],
            "puntos_fuertes": catalogo[m].puntos_fuertes[:3],
        })
    citas = []
    if lineas:
        for clip in ficha.clips:
            dichas = [l.texto for l in lineas
                      if l.hablante.lower() == ficha.experto and clip.inicio <= l.momento <= clip.fin]
            if dichas:
                texto = " ".join(dichas)
                citas.append({"tema": clip.tema, "inicio": clip.inicio,
                              "texto": texto if len(texto) <= 320 else texto[:317].rsplit(" ", 1)[0] + "…"})
    if modelo_recomendado:
        r = resumen[recomendado]
        resumen_corto = (f"{experto} te recomienda el {modelo_recomendado.nombre}: cumple {r['si']} de {r['total']} "
                         "de lo que pediste que se puede medir con las fichas oficiales.")
    else:
        resumen_corto = f"Tus finalistas, comparados con lo que le contaste a {experto}."
    texto_asistente = "\n".join([
        (f"Mi ficha de decisión de coche (Aurea Motors), tras mi videollamada con {experto} el "
         f"{ficha.fecha_llamada.day} de {MESES[ficha.fecha_llamada.month - 1]}."),
        "Lo que necesito: " + "; ".join(f"{n['nombre']}: {n['deseo']} ({n['etiqueta_importancia'].lower()})" for n in necesidades) + ".",
        "Finalistas: " + "; ".join(
            f"{t['modelo'].nombre} ({t['precio']}, {t['modelo'].plazas} plazas, {t['modelo'].autonomia_wltp_km} km WLTP, "
            f"maletero {t['modelo'].maletero_litros} l)" for t in tarjetas) + ".",
        (f"Recomendación de {experto}: {modelo_recomendado.nombre}. «{ficha.recomendacion.motivo}»" if modelo_recomendado else ""),
        ("Dudas pendientes: " + "; ".join(ficha.dudas_pendientes) + "." if ficha.dudas_pendientes else ""),
        "Las cifras son las de las fichas oficiales. Ayúdame a decidir sin inventar datos.",
    ]).replace("\n\n", "\n").strip()
    # Para la prueba: el coche que pidió probar, si no el recomendado.
    modelo_prueba = catalogo[(solicitud or {}).get("modelo") or recomendado or ficha.finalistas[0]]
    votos = votos or []
    recuento = {m: [v for v in votos if v["modelo"] == m] for m in ficha.finalistas}
    if decision and decision.get("modelo") in catalogo:
        decision = {**decision, "nombre": catalogo[decision["modelo"]].nombre,
                    "es_rec": decision["modelo"] == recomendado}
    else:
        decision = None
    if decision:
        texto_asistente += f"\nYa he decidido: me quedo con el {decision['nombre']}."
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
        fecha=f"{ficha.fecha_llamada.day} de {MESES[ficha.fecha_llamada.month - 1]}",
        criterios=[
            {
                "nombre": nombre_criterio(c.criterio),
                "deseo": describir_deseo(c),
                "texto": f"{nombre_criterio(c.criterio)}: {describir_deseo(c)}",
                "importancia": c.importancia.value,
                "etiqueta_importancia": IMPORTANCIA[c.importancia.value],
            }
            for c in sorted(ficha.criterios, key=lambda c: ORDEN_IMPORTANCIA[c.importancia.value])
        ],
        finalistas=[catalogo[m] for m in ficha.finalistas],
        tabla=tabla,
        resumen=resumen,
        recomendado=recomendado,
        modelo_recomendado=modelo_recomendado,
        nombre_recomendado=modelo_recomendado.nombre if modelo_recomendado else "",
        motorizacion=MOTORIZACION.get(modelo_recomendado.motorizacion.value, "") if modelo_recomendado else "",
        precio=f"{modelo_recomendado.precio_tarifa_eur:,} €".replace(",", ".") if modelo_recomendado else "",
        paso_tres=PASO_TRES[ficha.siguiente_paso.tipo],
        siguiente_paso=texto_paso,
        boton_principal=boton,
        preguntas=preguntas or [],
        solicitud=solicitud,
        dias=[{"valor": d.isoformat(), "texto": dia_corto(d)} for d in (dias or [])],
        horas=HORAS,
        pide_modelo=PIDE[ficha.siguiente_paso.tipo][0],
        pide_cita=PIDE[ficha.siguiente_paso.tipo][1],
        titulo_paso=TITULO[ficha.siguiente_paso.tipo],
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
        print(f"Escrita {ruta.relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
