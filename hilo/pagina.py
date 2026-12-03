"""Genera la página «Tu decisión» a partir de una ficha de decisión.

Uso:
    uv run python -m hilo.pagina llamada_01   # escribe salida/tu_decision_llamada_01.html
"""

from __future__ import annotations

import json
import sys

from jinja2 import Environment, FileSystemLoader, select_autoescape

from hilo.catalogo import RAIZ, cargar_catalogo, comprobar_contra_catalogo
from hilo.comparativa import describir_deseo, tabla_comparativa
from hilo.modelos import FichaDecision, ModeloCoche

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
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
         "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
SIGUIENTE_PASO = {
    "prueba_conduccion": ("Una prueba de conducción, cuando te venga bien.", "Reservar prueba"),
    "nueva_llamada": ("Volver a hablar con tu experto.", "Hablar con mi experto"),
    "presupuesto": ("Un presupuesto del concesionario con el precio final.", "Pedir presupuesto"),
    "ninguno": ("Tómate tu tiempo. Si te surge algo, escríbenos.", "Hablar con mi experto"),
}

_entorno = Environment(loader=FileSystemLoader(DIR_PLANTILLAS), autoescape=select_autoescape(["html"]))


def cargar_ficha(nombre: str) -> FichaDecision:
    datos = json.loads((DIR_FICHAS_DECISION / f"{nombre}.json").read_text(encoding="utf-8"))
    return FichaDecision.model_validate(datos)


def generar_html(ficha: FichaDecision, catalogo: dict[str, ModeloCoche]) -> str:
    comprobar_contra_catalogo(ficha, catalogo)
    experto = ficha.experto.replace("_", " ").title()
    texto_paso, boton = SIGUIENTE_PASO[ficha.siguiente_paso.tipo]
    recomendado = ficha.recomendacion.modelo if ficha.recomendacion else None
    return _entorno.get_template("tu_decision.html").render(
        ficha=ficha,
        experto=experto,
        fecha=f"{ficha.fecha_llamada.day} de {MESES[ficha.fecha_llamada.month - 1]}",
        criterios=[
            {
                "texto": f"{NOMBRES.get(c.criterio, c.criterio.replace('_', ' ').capitalize())}: {describir_deseo(c)}",
                "importancia": c.importancia.value,
                "etiqueta_importancia": IMPORTANCIA[c.importancia.value],
            }
            for c in ficha.criterios
        ],
        finalistas=[catalogo[m] for m in ficha.finalistas],
        tabla=tabla_comparativa(ficha.criterios, ficha.finalistas, catalogo),
        recomendado=recomendado,
        nombre_recomendado=catalogo[recomendado].nombre if recomendado else "",
        siguiente_paso=texto_paso,
        boton_principal=boton,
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
