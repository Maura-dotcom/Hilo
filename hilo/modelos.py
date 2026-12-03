"""Formatos de datos de Hilo.

Dos familias de objetos:

* ``ModeloCoche``: la ficha oficial de un producto (datos de catálogo).
  Es la única fuente de cifras: el modelo de lenguaje nunca las inventa.
* ``FichaDecision``: el corazón de Hilo. Nace durante la videollamada,
  la aprueba el experto y acompaña al cliente hasta que decide.
"""

from __future__ import annotations

from datetime import date
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

# "mm:ss" dentro de la llamada (por ejemplo "03:12").
Momento = Annotated[str, StringConstraints(pattern=r"^\d{2}:[0-5]\d$")]

# Identificadores en minúsculas con guiones bajos (por ejemplo "aurea_brisa_lr").
Slug = Annotated[str, StringConstraints(pattern=r"^[a-z0-9]+(_[a-z0-9]+)*$")]


def segundos(momento: str) -> int:
    """Convierte "mm:ss" en segundos."""
    minutos, segs = momento.split(":")
    return int(minutos) * 60 + int(segs)


class _Base(BaseModel):
    # Rechaza campos desconocidos: si el modelo de lenguaje se inventa
    # un campo, preferimos un error a perderlo en silencio.
    model_config = ConfigDict(extra="forbid")


# ---------------------------------------------------------------------------
# Catálogo
# ---------------------------------------------------------------------------


class Motorizacion(StrEnum):
    ELECTRICO = "electrico"
    HIBRIDO_ENCHUFABLE = "hibrido_enchufable"
    HIBRIDO = "hibrido"
    GASOLINA = "gasolina"


class ModeloCoche(_Base):
    """Ficha oficial de un modelo de Aurea Motors (marca ficticia)."""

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
    # Autonomía total (WLTP). En un híbrido enchufable, la combinada.
    autonomia_wltp_km: int = Field(gt=0)
    # Solo en eléctrico, en modo 100% eléctrico para híbridos enchufables.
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
                raise ValueError("un eléctrico lleva etiqueta 0")
            if self.autonomia_electrica_km not in (None, self.autonomia_wltp_km):
                raise ValueError("en un eléctrico, ambas autonomías coinciden")
        return self


# ---------------------------------------------------------------------------
# Ficha de decisión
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
    """Algo que el cliente necesita, tal y como lo dijo en la llamada."""

    criterio: Slug
    # Texto libre o número: ">= 400", 5, "garaje comunitario"...
    valor: str | int | float
    importancia: Importancia
    momento: Momento
    # Frase literal del cliente que justifica el criterio (opcional).
    cita: str | None = None


class Recomendacion(_Base):
    """La recomendación es del experto; la IA solo la resume."""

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
            raise ValueError("el clip debe terminar después de empezar")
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
                raise ValueError("la recomendación debe ser uno de los finalistas")
            if self.recomendacion.autor != self.experto:
                raise ValueError("la recomendación debe ser del experto de la llamada")
        nombres = [c.criterio for c in self.criterios]
        if len(set(nombres)) != len(nombres):
            raise ValueError("criterios repetidos")
        if self.estado != EstadoFicha.BORRADOR and self.recomendacion is None:
            raise ValueError("no se aprueba una ficha sin recomendación del experto")
        return self

    # -- Ciclo de vida: borrador -> aprobada -> enviada -----------------------

    def aprobar(self) -> FichaDecision:
        """El experto valida la ficha con un clic."""
        if self.estado != EstadoFicha.BORRADOR:
            raise ValueError(f"solo se aprueba un borrador (estado: {self.estado})")
        return self._con_estado(EstadoFicha.APROBADA)

    def enviar(self) -> FichaDecision:
        """La ficha llega al cliente. Nunca sin aprobación del experto."""
        if self.estado != EstadoFicha.APROBADA:
            raise ValueError("solo se envía una ficha aprobada por el experto")
        return self._con_estado(EstadoFicha.ENVIADA)

    def _con_estado(self, estado: EstadoFicha) -> FichaDecision:
        # Revalida el objeto completo con el nuevo estado.
        return FichaDecision.model_validate({**self.model_dump(), "estado": estado})

