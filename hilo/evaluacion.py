"""Measures criteria extraction against the hand-written records.

Usage (simulated mode costs nothing; HILO_MODO=real needs credentials and spends tokens):

    uv run python -m hilo.evaluacion            # all calls
    uv run python -m hilo.evaluacion llamada_01 # just one

Saves what was extracted in ``data/extraidos/`` and shows the plan's metric:
criteria extracted correctly = correct criteria / expected criteria (target: 90%).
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
    """Compares by criterion name and, if it matches, checks the importance."""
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
        print("Simulated mode: the answers come from data/evaluacion, so the result")
        print("is always perfect. It tests the system, not the model.\n")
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
            print(f"  missing: {', '.join(r.faltan)}")
        if r.sobran:
            print(f"  extra: {', '.join(r.sobran)}")
        if r.importancia_distinta:
            print(f"  different importance: {', '.join(r.importancia_distinta)}")
    if total_esperados:
        print(f"\nTotal: {total_aciertos}/{total_esperados} ({total_aciertos / total_esperados:.0%}) · target 90%")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
