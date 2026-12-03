"""Rules of the decision record."""

import copy

import pytest
from pydantic import ValidationError

from hilo.modelos import EstadoFicha, FichaDecision

FICHA_MINIMA = {
    "id": "dec_0100",
    "cliente": {"nombre": "Marta"},
    "experto": "laura",
    "fecha_llamada": "2026-12-10",
    "criterios": [
        {"criterio": "plazas", "valor": 5, "importancia": "alta", "momento": "01:35"},
    ],
    "finalistas": ["aurea_brisa_lr", "aurea_terra"],
    "recomendacion": {"modelo": "aurea_brisa_lr", "motivo": "Encaja.", "autor": "laura"},
    "siguiente_paso": {"tipo": "prueba_conduccion"},
}


def ficha(**cambios):
    datos = copy.deepcopy(FICHA_MINIMA)
    datos.update(cambios)
    return datos


def test_ficha_minima_valida():
    f = FichaDecision.model_validate(ficha())
    assert f.estado == EstadoFicha.BORRADOR
    assert f.cliente.idioma == "es"


def test_rechaza_campos_inventados():
    with pytest.raises(ValidationError):
        FichaDecision.model_validate(ficha(descuento="10%"))


@pytest.mark.parametrize("finalistas", [[], ["a", "b", "c", "d"], ["aurea_terra", "aurea_terra"]])
def test_entre_uno_y_tres_finalistas_sin_repetir(finalistas):
    with pytest.raises(ValidationError):
        FichaDecision.model_validate(ficha(finalistas=finalistas))


def test_recomendacion_debe_ser_finalista():
    rec = {"modelo": "aurea_nube", "motivo": "x", "autor": "laura"}
    with pytest.raises(ValidationError, match="finalists"):
        FichaDecision.model_validate(ficha(recomendacion=rec))


def test_recomendacion_debe_ser_del_experto():
    rec = {"modelo": "aurea_brisa_lr", "motivo": "x", "autor": "otra_persona"}
    with pytest.raises(ValidationError, match="expert"):
        FichaDecision.model_validate(ficha(recomendacion=rec))


@pytest.mark.parametrize("momento", ["3:12", "03:60", "momento"])
def test_momento_con_formato_mm_ss(momento):
    criterios = [{"criterio": "plazas", "valor": 5, "importancia": "alta", "momento": momento}]
    with pytest.raises(ValidationError):
        FichaDecision.model_validate(ficha(criterios=criterios))


def test_clip_termina_despues_de_empezar():
    clips = [{"inicio": "06:05", "fin": "05:40", "tema": "autonomía"}]
    with pytest.raises(ValidationError, match="clip"):
        FichaDecision.model_validate(ficha(clips=clips))


def test_ciclo_de_vida_borrador_aprobada_enviada():
    f = FichaDecision.model_validate(ficha())
    aprobada = f.aprobar()
    assert aprobada.estado == EstadoFicha.APROBADA
    assert aprobada.enviar().estado == EstadoFicha.ENVIADA
    assert f.estado == EstadoFicha.BORRADOR  # the original does not change


def test_no_se_envia_sin_aprobar():
    with pytest.raises(ValueError, match="approved"):
        FichaDecision.model_validate(ficha()).enviar()


def test_no_se_aprueba_sin_recomendacion():
    f = FichaDecision.model_validate(ficha(recomendacion=None))
    with pytest.raises(ValidationError, match="recommendation"):
        f.aprobar()
