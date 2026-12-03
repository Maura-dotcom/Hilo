"""Mide la extracción de criterios contra las fichas escritas a mano.

Uso (en modo simulado no gasta nada; con HILO_MODO=real necesita credenciales y gasta tokens):

    uv run python -m hilo.evaluacion            # todas las llamadas
    uv run python -m hilo.evaluacion llamada_01 # solo una

Guarda lo extraído en ``data/extraidos/`` y muestra la métrica del plan:
criterios bien extraídos = criterios correctos / criterios esperados (objetivo: 90%).
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass, field

from hilo.catalogo import RAIZ
from hilo.modelos import Criterio, FichaDecision

DIR_TRANSCRIPCIONES = RAIZ / "data" / "transcripciones"
DIR_EVALUACION = RAIZ / "data" / "evaluacion"
DIR_EXTRAIDOS = RAIZ / "data" / "extraidos"


@dataclass
class Resultado:
    llamada: str
    esperados: int
    aciertos: list[str] = field(default_factory=list)
    faltan: list[str] = field(default_factory=list)
    sobran: list[str] = field(default_factory=list)
    importancia_distinta: list[str] = field(default_factory=list)

    @property
    def cobertura(self) -> float:
        return len(self.aciertos) / self.esperados if self.esperados else 1.0


def comparar(llamada: str, extraidos: list[Criterio], esperados: list[Criterio]) -> Resultado:
    """Compara por nombre de criterio y, si coincide, revisa la importancia."""
    por_nombre = {c.criterio: c for c in extraidos}
    r = Resultado(llamada=llamada, esperados=len(esperados))
    for e in esperados:
        x = por_nombre.get(e.criterio)
        if x is None:
            r.faltan.append(e.criterio)
            continue
        r.aciertos.append(e.criterio)
        if x.importancia != e.importancia:
            r.importancia_distinta.append(f"{e.criterio} ({x.importancia} ≠ {e.importancia})")
    nombres_esperados = {e.criterio for e in esperados}
    r.sobran = [c.criterio for c in extraidos if c.criterio not in nombres_esperados]
    return r


def esperados_de(llamada: str) -> list[Criterio]:
    datos = json.loads((DIR_EVALUACION / f"{llamada}.json").read_text(encoding="utf-8"))
    return FichaDecision.model_validate(datos).criterios


def main(argv: list[str]) -> int:
    from hilo.extraccion import extraer_de_archivo
    from hilo.llm import crear_cliente, modo

    if modo() == "simulado":
        print("Modo simulado: las respuestas salen de data/evaluacion, así que el resultado")
        print("siempre es perfecto. Sirve para probar el sistema, no el modelo.\n")
    llamadas = argv or sorted(p.stem for p in DIR_TRANSCRIPCIONES.glob("*.txt"))
    cliente = crear_cliente()
    DIR_EXTRAIDOS.mkdir(exist_ok=True)
    total_aciertos = total_esperados = 0
    for llamada in llamadas:
        criterios = extraer_de_archivo(DIR_TRANSCRIPCIONES / f"{llamada}.txt", cliente=cliente)
        (DIR_EXTRAIDOS / f"{llamada}.json").write_text(
            json.dumps([c.model_dump(mode="json") for c in criterios], ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        r = comparar(llamada, criterios, esperados_de(llamada))
        total_aciertos += len(r.aciertos)
        total_esperados += r.esperados
        print(f"{llamada}: {len(r.aciertos)}/{r.esperados} ({r.cobertura:.0%})")
        if r.faltan:
            print(f"  faltan: {', '.join(r.faltan)}")
        if r.sobran:
            print(f"  sobran: {', '.join(r.sobran)}")
        if r.importancia_distinta:
            print(f"  importancia distinta: {', '.join(r.importancia_distinta)}")
    if total_esperados:
        print(f"\nTotal: {total_aciertos}/{total_esperados} ({total_aciertos / total_esperados:.0%}) · objetivo 90%")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
