"""Coherencia de los datos inventados: catálogo, transcripciones y evaluación."""

import json
import re
from pathlib import Path

import pytest

from hilo.catalogo import RAIZ, cargar_catalogo, comprobar_contra_catalogo
from hilo.modelos import FichaDecision

DIR_TRANSCRIPCIONES = RAIZ / "data" / "transcripciones"
DIR_EVALUACION = RAIZ / "data" / "evaluacion"
EVALUACIONES = sorted(DIR_EVALUACION.glob("*.json"))


def momentos_de(transcripcion: Path) -> set[str]:
    return set(re.findall(r"^\[(\d{2}:\d{2})\]", transcripcion.read_text(encoding="utf-8"), re.M))


def test_catalogo_tiene_tres_modelos():
    assert set(cargar_catalogo()) == {"aurea_brisa_lr", "aurea_terra", "aurea_nube"}


def test_hay_tres_transcripciones_con_su_evaluacion():
    transcripciones = {p.stem for p in DIR_TRANSCRIPCIONES.glob("*.txt")}
    assert len(transcripciones) >= 3
    assert {p.stem for p in EVALUACIONES} == transcripciones


@pytest.mark.parametrize("ruta", EVALUACIONES, ids=lambda p: p.stem)
def test_evaluacion_es_ficha_valida(ruta):
    ficha = FichaDecision.model_validate(json.loads(ruta.read_text(encoding="utf-8")))
    comprobar_contra_catalogo(ficha, cargar_catalogo())


@pytest.mark.parametrize("ruta", EVALUACIONES, ids=lambda p: p.stem)
def test_momentos_existen_en_la_transcripcion(ruta):
    """Cada criterio y cada clip apunta a un momento real de la llamada."""
    ficha = FichaDecision.model_validate(json.loads(ruta.read_text(encoding="utf-8")))
    momentos = momentos_de(DIR_TRANSCRIPCIONES / f"{ruta.stem}.txt")
    usados = {c.momento for c in ficha.criterios}
    usados |= {m for clip in ficha.clips for m in (clip.inicio, clip.fin)}
    assert usados <= momentos, f"momentos que no están en la llamada: {usados - momentos}"
