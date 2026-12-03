"""Picks the finalists and builds the comparison table.

No language model here: everything is rules, and every figure is copied from
the product sheets (``data/fichas``). That way a made-up range or price can't
appear.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Callable

from hilo.idioma import _, decimal, euros, miles
from hilo.modelos import Criterio, Importancia, ModeloCoche

PESO = {Importancia.ALTA: 3, Importancia.MEDIA: 2, Importancia.BAJA: 1}


def _limite(valor: Any) -> tuple[str, float] | None:
    """">= 400" -> (">=", 400.0); 5 -> ("=", 5.0); free text -> None."""
    if isinstance(valor, (int, float)):
        return "=", float(valor)
    m = re.fullmatch(r"\s*(>=|<=|>|<|=)?\s*(\d+(?:[.,]\d+)?)\s*", str(valor))
    if not m:
        return None
    return m.group(1) or "=", float(m.group(2).replace(",", "."))


def _comparar(dato: float, valor: Any, por_defecto: str) -> bool | None:
    limite = _limite(valor)
    if limite is None:
        return None
    op, n = limite
    if op == "=":
        op = por_defecto
    return {">=": dato >= n, "<=": dato <= n, ">": dato > n, "<": dato < n, "=": dato == n}[op]


@dataclass(frozen=True)
class Regla:
    """How a client's criterion relates to the product sheet."""

    etiqueta: str
    campos: tuple[str, ...]  # ModeloCoche fields shown in the table
    unidades: tuple[str, ...]
    # Returns True/False if it can be checked, None if it is subjective.
    cumple: Callable[[ModeloCoche, Any], bool | None] = lambda m, v: None


REGLAS: dict[str, Regla] = {
    "presupuesto_eur": Regla("List price", ("precio_tarifa_eur",), ("€",),
                             lambda m, v: _comparar(m.precio_tarifa_eur, v, "<=")),
    "plazas": Regla("Seats", ("plazas",), ("",),
                    lambda m, v: _comparar(m.plazas, v, ">=")),
    "autonomia_km": Regla("WLTP range", ("autonomia_wltp_km",), ("km",),
                          lambda m, v: _comparar(m.autonomia_wltp_km, v, ">=")),
    "etiqueta_dgt": Regla("DGT label", ("etiqueta_dgt",), ("",),
                          lambda m, v: m.etiqueta_dgt == str(v).strip().upper()),
    "traccion": Regla("Drive", ("traccion",), ("",),
                      lambda m, v: (m.traccion == "total") if "total" in str(v).lower() else None),
    "maletero": Regla("Boot", ("maletero_litros",), ("l",)),
    "carga": Regla("Home charging / fast 10-80%", ("carga_ac_kw", "carga_dc_10_80_min"), ("kW", "min")),
    "km_diarios": Regla("Electric range", ("autonomia_electrica_km",), ("km",),
                        lambda m, v: _comparar(m.autonomia_electrica_km or 0, v, ">=")),
    "facil_de_aparcar": Regla("Length", ("longitud_mm",), ("mm",)),
    "posicion_conduccion": Regla("Body type", ("carroceria",), ("",)),
}


def evaluar(modelo: ModeloCoche, criterio: Criterio) -> bool | None:
    regla = REGLAS.get(criterio.criterio)
    if regla is None:
        return None
    return regla.cumple(modelo, criterio.valor)


@dataclass
class Candidato:
    modelo: ModeloCoche
    puntos: int = 0
    falla_alta: list[str] = field(default_factory=list)
    falla: list[str] = field(default_factory=list)


def puntuar(modelo: ModeloCoche, criterios: list[Criterio]) -> Candidato:
    c = Candidato(modelo)
    for crit in criterios:
        r = evaluar(modelo, crit)
        if r is True:
            c.puntos += PESO[crit.importancia]
        elif r is False:
            c.falla.append(crit.criterio)
            if crit.importancia == Importancia.ALTA:
                c.falla_alta.append(crit.criterio)
    return c


def elegir_finalistas(
    criterios: list[Criterio], catalogo: dict[str, ModeloCoche], maximo: int = 3
) -> list[str]:
    """Proposes finalists to the advisor (who has the last word).

    1. Drops the models that fail any high-importance criterion.
    2. Sorts the rest by points (high 3, medium 2, low 1) and, on a tie, by price.
    3. If only one is left, adds as an alternative the best model that only
       fails on budget: money can sometimes stretch; seats can't.
    """
    candidatos = [puntuar(m, criterios) for m in catalogo.values()]
    orden = lambda c: (-c.puntos, c.modelo.precio_tarifa_eur)  # noqa: E731
    validos = sorted((c for c in candidatos if not c.falla_alta), key=orden)
    if len(validos) < 2:
        solo_presupuesto = sorted(
            (c for c in candidatos if c.falla_alta and set(c.falla) == {"presupuesto_eur"}), key=orden
        )
        validos += solo_presupuesto[: 2 - len(validos)]
    if not validos:  # nothing fits: show the ones that fail least
        validos = sorted(candidatos, key=lambda c: (len(c.falla_alta), *orden(c)))[:1]
    return [c.modelo.id for c in validos[:maximo]]


def describir_deseo(criterio: Criterio) -> str:
    """What the client asked for, in words: ">= 400" -> "at least 400 km"."""
    unidades = {"presupuesto_eur": "€", "autonomia_km": "km", "km_diarios": _("km a day"), "plazas": _("seats")}
    limite = _limite(criterio.valor)
    if limite is None or criterio.criterio not in unidades:
        return _(str(criterio.valor))
    op, n = limite
    cifra = _formatear(n, unidades[criterio.criterio])
    return {">=": _("at least {cifra}", cifra=cifra), ">": _("more than {cifra}", cifra=cifra),
            "<=": _("up to {cifra}", cifra=cifra), "<": _("less than {cifra}", cifra=cifra), "=": cifra}[op]


@dataclass
class Fila:
    criterio: str
    etiqueta: str
    deseo: str  # what the client asked for, in their terms
    importancia: Importancia
    valores: dict[str, str]  # model -> text shown (figures copied from the sheet)
    cumple: dict[str, bool | None]


def _formatear(valor: Any, unidad: str) -> str:
    if valor is None:
        return "—"
    if isinstance(valor, float) and valor.is_integer():
        valor = int(valor)
    if isinstance(valor, int) and unidad == "€":
        return euros(valor)
    if isinstance(valor, int):
        texto = miles(valor)
    elif isinstance(valor, float):
        texto = decimal(valor)
    else:
        texto = _(str(valor))
    return f"{texto} {unidad}".strip()


def tabla_comparativa(
    criterios: list[Criterio], finalistas: list[str], catalogo: dict[str, ModeloCoche]
) -> list[Fila]:
    """One row per client criterion that can be looked up on the sheet.

    Sorted by importance. Criteria without a rule (for example, a new one the
    model invents) get no row: better to show nothing than a figure that does
    not come from the sheet.
    """
    filas = []
    for crit in sorted(criterios, key=lambda c: -PESO[c.importancia]):
        regla = REGLAS.get(crit.criterio)
        if regla is None:
            continue
        valores, cumple = {}, {}
        for mid in finalistas:
            m = catalogo[mid]
            partes = [_formatear(getattr(m, campo), u) for campo, u in zip(regla.campos, regla.unidades)]
            valores[mid] = " · ".join(partes)
            cumple[mid] = evaluar(m, crit)
        filas.append(Fila(crit.criterio, _(regla.etiqueta), describir_deseo(crit), crit.importancia, valores, cumple))
    return filas
