"""Hilo's data formats.

Dos familias de objetos:

* ``ModeloCoche``: the official sheet of a product (catalogue data).
  It is the only source of figures: the language model never makes them up.
* ``FichaDecision``: the heart of Hilo. It is born during the video call,
  the expert approves it and it stays with the client until they decide.
"""

from __future__ import annotations

from datetime import date
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

# "mm:ss" within the call (for example "03:12").
Momento = Annotated[str, StringConstraints(pattern=r"^\d{2}:[0-5]\d$")]

# Lowercase ids with underscores (for example "aurea_brisa_lr").
Slug = Annotated[str, StringConstraints(pattern=r"^[a-z0-9]+(_[a-z0-9]+)*$")]


def segundos(momento: str) -> int:
    """Converts "mm:ss" to seconds."""
    minutos, segs = momento.split(":")
    return int(minutos) * 60 + int(segs)


class _Base(BaseModel):
    # Rejects unknown fields: if the language model makes up a field,
    # we'd rather get an error than lose it silently.
    model_config = ConfigDict(extra="forbid")


# ---------------------------------------------------------------------------
# Catalogue
# ---------------------------------------------------------------------------


class Motorizacion(StrEnum):
    ELECTRICO = "electrico"
    HIBRIDO_ENCHUFABLE = "hibrido_enchufable"
    HIBRIDO = "hibrido"
    GASOLINA = "gasolina"


class ModeloCoche(_Base):
    """Official sheet of an Aurea Motors model (fictional brand)."""

    id: Slug
    nombre: str
    carroceria: str
    motorizacion: Motorizacion
    precio_tarifa_eur: int = Field(gt=0)
    plazas: int = Field(ge=2, le=9)
    maletero_litros: int = Field(gt=0)
    longitud_mm: int = Field(gt=0)
    potencia_cv: int = Field(gt=0)
    aceleracion_0_100_s: float = Field(gt=0)
    traccion: Literal["delantera", "trasera", "total"]
    etiqueta_dgt: Literal["0", "ECO", "C", "B"]
    # Total range (WLTP). For a plug-in hybrid, the combined one.
    autonomia_wltp_km: int = Field(gt=0)
    # Electric only: in 100% electric mode for plug-in hybrids.
    autonomia_electrica_km: int | None = Field(default=None, gt=0)
    bateria_kwh: float | None = Field(default=None, gt=0)
    carga_ac_kw: float | None = Field(default=None, gt=0)
    carga_dc_kw: float | None = Field(default=None, gt=0)
    carga_dc_10_80_min: int | None = Field(default=None, gt=0)
    garantia_anos: int = Field(gt=0)
    garantia_bateria_anos: int | None = Field(default=None, gt=0)
    puntos_fuertes: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _coherencia_electrica(self) -> ModeloCoche:
        enchufable = self.motorizacion in (
            Motorizacion.ELECTRICO,
            Motorizacion.HIBRIDO_ENCHUFABLE,
        )
        if enchufable and (self.bateria_kwh is None or self.carga_ac_kw is None):
            raise ValueError("un modelo enchufable necesita bateria_kwh y carga_ac_kw")
        if self.motorizacion == Motorizacion.ELECTRICO:
            if self.etiqueta_dgt != "0":
                raise ValueError("an electric car has the 0 label")
            if self.autonomia_electrica_km not in (None, self.autonomia_wltp_km):
                raise ValueError("in an electric car, both ranges are the same")
        return self


# ---------------------------------------------------------------------------
# Decision record
# ---------------------------------------------------------------------------


class Importancia(StrEnum):
    ALTA = "alta"
    MEDIA = "media"
    BAJA = "baja"


class EstadoFicha(StrEnum):
    BORRADOR = "borrador"
    APROBADA = "aprobada"
    ENVIADA = "enviada"


class Cliente(_Base):
    nombre: str = Field(min_length=1)
    idioma: Annotated[str, StringConstraints(pattern=r"^[a-z]{2}$")] = "es"


class Criterio(_Base):
    """Something the client needs, as they said it on the call."""

    criterio: Slug
    # Free text or a number: ">= 400", 5, "garaje comunitario"...
    valor: str | int | float
    importancia: Importancia
    momento: Momento
    # The client's literal sentence that supports the criterion (optional).
    cita: str | None = None


class Recomendacion(_Base):
    """The recommendation is the expert's; the AI only summarises it."""

    modelo: Slug
    motivo: str = Field(min_length=1)
    autor: Slug


class Clip(_Base):
    inicio: Momento
    fin: Momento
    tema: str = Field(min_length=1)

    @model_validator(mode="after")
    def _orden(self) -> Clip:
        if segundos(self.fin) <= segundos(self.inicio):
            raise ValueError("the clip must end after it starts")
        return self


class SiguientePaso(_Base):
    tipo: Literal["prueba_conduccion", "nueva_llamada", "presupuesto", "ninguno"]
    estado: Literal["pendiente", "reservado", "hecho"] = "pendiente"
    fecha: date | None = None


class FichaDecision(_Base):
    id: Annotated[str, StringConstraints(pattern=r"^dec_\d{4,}$")]
    cliente: Cliente
    experto: Slug
    fecha_llamada: date
    criterios: list[Criterio] = Field(min_length=1)
    finalistas: list[Slug] = Field(min_length=1, max_length=3)
    recomendacion: Recomendacion | None = None
    dudas_pendientes: list[str] = Field(default_factory=list)
    clips: list[Clip] = Field(default_factory=list, max_length=3)
    siguiente_paso: SiguientePaso
    estado: EstadoFicha = EstadoFicha.BORRADOR

    @model_validator(mode="after")
    def _coherencia(self) -> FichaDecision:
        if len(set(self.finalistas)) != len(self.finalistas):
            raise ValueError("finalistas repetidos")
        if self.recomendacion is not None:
            if self.recomendacion.modelo not in self.finalistas:
                raise ValueError("the recommendation must be one of the finalists")
            if self.recomendacion.autor != self.experto:
                raise ValueError("the recommendation must come from the call's expert")
        nombres = [c.criterio for c in self.criterios]
        if len(set(nombres)) != len(nombres):
            raise ValueError("criterios repetidos")
        if self.estado != EstadoFicha.BORRADOR and self.recomendacion is None:
            raise ValueError("a record is not approved without the expert's recommendation")
        return self

    # -- Lifecycle: draft -> approved -> sent ----------------------------------

    def aprobar(self) -> FichaDecision:
        """The expert approves the record with one click."""
        if self.estado != EstadoFicha.BORRADOR:
            raise ValueError(f"solo se aprueba un borrador (estado: {self.estado})")
        return self._con_estado(EstadoFicha.APROBADA)

    def enviar(self) -> FichaDecision:
        """The record reaches the client. Never without the expert's approval."""
        if self.estado != EstadoFicha.APROBADA:
            raise ValueError("only a record approved by the expert is sent")
        return self._con_estado(EstadoFicha.ENVIADA)

    def _con_estado(self, estado: EstadoFicha) -> FichaDecision:
        # Revalidates the whole object with the new state.
        return FichaDecision.model_validate({**self.model_dump(), "estado": estado})

