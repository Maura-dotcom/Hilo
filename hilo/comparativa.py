"""Elige finalistas y construye la tabla comparativa.

Aquí no interviene el modelo de lenguaje: todo son reglas y todas las cifras
se copian de las fichas de producto (``data/fichas``). Así es imposible que
aparezca una autonomía o un precio inventados.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Callable

from hilo.modelos import Criterio, Importancia, ModeloCoche

PESO = {Importancia.ALTA: 3, Importancia.MEDIA: 2, Importancia.BAJA: 1}


def _limite(valor: Any) -> tuple[str, float] | None:
    """">= 400" -> (">=", 400.0); 5 -> ("=", 5.0); texto libre -> None."""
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
    """Cómo se relaciona un criterio del cliente con la ficha de producto."""

    etiqueta: str
    campos: tuple[str, ...]  # campos de ModeloCoche que se muestran en la tabla
    unidades: tuple[str, ...]
    # Devuelve True/False si se puede comprobar, None si es subjetivo.
    cumple: Callable[[ModeloCoche, Any], bool | None] = lambda m, v: None


REGLAS: dict[str, Regla] = {
    "presupuesto_eur": Regla("Precio de tarifa", ("precio_tarifa_eur",), ("€",),
                             lambda m, v: _comparar(m.precio_tarifa_eur, v, "<=")),
    "plazas": Regla("Plazas", ("plazas",), ("",),
                    lambda m, v: _comparar(m.plazas, v, ">=")),
    "autonomia_km": Regla("Autonomía WLTP", ("autonomia_wltp_km",), ("km",),
                          lambda m, v: _comparar(m.autonomia_wltp_km, v, ">=")),
    "etiqueta_dgt": Regla("Etiqueta DGT", ("etiqueta_dgt",), ("",),
                          lambda m, v: m.etiqueta_dgt == str(v).strip().upper()),
    "traccion": Regla("Tracción", ("traccion",), ("",),
                      lambda m, v: (m.traccion == "total") if "total" in str(v).lower() else None),
    "maletero": Regla("Maletero", ("maletero_litros",), ("l",)),
    "carga": Regla("Carga en casa / rápida 10-80%", ("carga_ac_kw", "carga_dc_10_80_min"), ("kW", "min")),
    "km_diarios": Regla("Autonomía en eléctrico", ("autonomia_electrica_km",), ("km",),
                        lambda m, v: _comparar(m.autonomia_electrica_km or 0, v, ">=")),
    "facil_de_aparcar": Regla("Longitud", ("longitud_mm",), ("mm",)),
    "posicion_conduccion": Regla("Carrocería", ("carroceria",), ("",)),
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
    """Propone finalistas para el experto (que tiene la última palabra).

    1. Descarta los modelos que no cumplen algún criterio de importancia alta.
    2. Ordena el resto por puntos (alta 3, media 2, baja 1) y, a igualdad, por precio.
    3. Si queda solo uno, añade como alternativa el mejor modelo que solo
       falla en el presupuesto: el dinero a veces se estira; las plazas, no.
    """
    candidatos = [puntuar(m, criterios) for m in catalogo.values()]
    orden = lambda c: (-c.puntos, c.modelo.precio_tarifa_eur)  # noqa: E731
    validos = sorted((c for c in candidatos if not c.falla_alta), key=orden)
    if len(validos) < 2:
        solo_presupuesto = sorted(
            (c for c in candidatos if c.falla_alta and set(c.falla) == {"presupuesto_eur"}), key=orden
        )
        validos += solo_presupuesto[: 2 - len(validos)]
    if not validos:  # nada encaja: se enseñan los que menos fallan
        validos = sorted(candidatos, key=lambda c: (len(c.falla_alta), *orden(c)))[:1]
    return [c.modelo.id for c in validos[:maximo]]


def describir_deseo(criterio: Criterio) -> str:
    """Lo que pidió el cliente, en palabras: ">= 400" -> "al menos 400 km"."""
    unidades = {"presupuesto_eur": "€", "autonomia_km": "km", "km_diarios": "km al día", "plazas": "plazas"}
    limite = _limite(criterio.valor)
    if limite is None or criterio.criterio not in unidades:
        return str(criterio.valor)
    op, n = limite
    cifra = _formatear(n, unidades[criterio.criterio])
    return {">=": f"al menos {cifra}", ">": f"más de {cifra}", "<=": f"hasta {cifra}",
            "<": f"menos de {cifra}", "=": cifra}[op]


@dataclass
class Fila:
    criterio: str
    etiqueta: str
    deseo: str  # lo que pidió el cliente, en sus términos
    importancia: Importancia
    valores: dict[str, str]  # modelo -> texto mostrado (cifras copiadas de la ficha)
    cumple: dict[str, bool | None]


def _formatear(valor: Any, unidad: str) -> str:
    if valor is None:
        return "—"
    if isinstance(valor, float) and valor.is_integer():
        valor = int(valor)
    if isinstance(valor, int):
        texto = f"{valor:,}".replace(",", ".")
    elif isinstance(valor, float):
        texto = str(valor).replace(".", ",")
    else:
        texto = str(valor)
    return f"{texto} {unidad}".strip()


def tabla_comparativa(
    criterios: list[Criterio], finalistas: list[str], catalogo: dict[str, ModeloCoche]
) -> list[Fila]:
    """Una fila por criterio del cliente que se puede mirar en la ficha.

    Ordenadas por importancia. Los criterios sin regla (por ejemplo, uno nuevo
    que invente el modelo) no generan fila: mejor no mostrar nada que mostrar
    un dato que no viene de la ficha.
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
        filas.append(Fila(crit.criterio, regla.etiqueta, describir_deseo(crit), crit.importancia, valores, cumple))
    return filas
