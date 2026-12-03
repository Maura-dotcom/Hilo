"""Después de la llamada: decidir en familia, novedades, coste a 5 años, lista para la prueba y «Ya he decidido»."""

from fastapi.testclient import TestClient

from app.main import app
from hilo.borrador import crear_borrador
from hilo.catalogo import cargar_catalogo
from hilo.checklist import checklist_prueba
from hilo.coste import comparar, km_anuales
from hilo.novedades import novedades
from hilo.transcripcion import leer, parsear

cliente = TestClient(app)
CATALOGO = cargar_catalogo()


# --- Decidir en familia ---------------------------------------------------------

def test_la_familia_vota_y_cada_persona_tiene_un_voto():
    r = cliente.post("/api/familia/llamada_01", json={"nombre": "Andrés", "modelo": "aurea_terra", "comentario": "Quiero probar los dos"})
    assert r.status_code == 201
    cliente.post("/api/familia/llamada_01", json={"nombre": "andrés", "modelo": "aurea_brisa_lr"})  # cambia su voto
    votos = cliente.get("/api/familia/llamada_01").json()
    assert len(votos) == 1 and votos[0]["modelo"] == "aurea_brisa_lr"
    html = cliente.get("/decision/llamada_01").text
    assert "Decidir en familia" in html and 'aria-label="andrés"' in html


def test_solo_se_vota_a_los_finalistas_y_con_nombre():
    assert cliente.post("/api/familia/llamada_01", json={"nombre": "Ana", "modelo": "aurea_nube"}).status_code == 422
    assert cliente.post("/api/familia/llamada_01", json={"nombre": "  ", "modelo": "aurea_terra"}).status_code == 422


def test_enlace_para_la_familia():
    html = cliente.get("/decision/llamada_01?invitado=1").text
    assert "La decisión de Marta" in html and "Marta ha compartido contigo su ficha" in html
    assert 'id="decidir"' not in html            # quien vota no cierra la ficha por Marta
    assert '"?invitado=1"' in cliente.get("/decision/llamada_01").text


# --- Qué ha cambiado desde tu llamada ---------------------------------------------

def test_novedades_solo_de_sus_finalistas_y_recalcula_el_presupuesto():
    ficha = crear_borrador("llamada_01")
    avisos = novedades(ficha, CATALOGO)
    assert avisos and {a["modelo"] for a in avisos} <= set(ficha.finalistas)
    baja = next(a for a in avisos if a["tipo"] == "precio")
    assert baja["precio_ahora"] == "36.700 €" and baja["ahorro"] == "1.200 €"
    assert baja["efecto"] == "Sigue dentro de tu presupuesto, con más margen."
    html = cliente.get("/decision/llamada_01").text
    assert "Qué ha cambiado desde tu llamada" in html and "Simulado" in html


# --- Coste real a 5 años ------------------------------------------------------------

def test_coste_usa_sus_km_y_el_precio_oficial():
    ficha = crear_borrador("llamada_01")
    assert km_anuales(ficha) == 18000            # 60 km al día × 300 días
    c = comparar(ficha, CATALOGO)
    brisa = next(f for f in c["filas"] if f["id"] == "aurea_brisa_lr")
    assert brisa["compra"] == CATALOGO["aurea_brisa_lr"].precio_tarifa_eur
    assert brisa["total"] == brisa["compra"] + brisa["energia"] + brisa["seguro"] + brisa["mantenimiento"]
    assert [f["id"] for f in c["filas"]] == ["aurea_brisa_lr", "aurea_terra"] and c["diferencia"] > 0


def test_sin_garaje_la_energia_sale_mas_cara():
    javier = crear_borrador("llamada_02")
    marta = crear_borrador("llamada_01")
    brisa = CATALOGO["aurea_brisa_lr"]
    from hilo.coste import euros_por_km
    assert euros_por_km(brisa, javier) > euros_por_km(brisa, marta)


def test_la_pagina_marca_el_coste_como_estimacion():
    html = cliente.get("/decision/llamada_01").text
    assert "Lo que te costaría de verdad en 5 años" in html and "Estimación" in html
    assert "datos ficticios de Aurea Motors" in html


# --- Lista para la prueba -------------------------------------------------------------

def test_lista_de_la_prueba_sale_de_lo_que_conto():
    ficha = crear_borrador("llamada_01")
    items = checklist_prueba(ficha, CATALOGO["aurea_brisa_lr"], parsear(leer("llamada_01")))
    textos = " ".join(i["texto"] for i in items)
    assert "sillitas" in textos                       # viajan con niños
    assert "Que conduzca también tu marido" in textos  # no estuvo en la llamada
    assert all(i["porque"] for i in items)


def test_lista_sin_garaje_no_habla_de_cargar_en_casa():
    ficha = crear_borrador("llamada_02")
    items = checklist_prueba(ficha, CATALOGO["aurea_nube"], parsear(leer("llamada_02")))
    textos = " ".join(i["texto"] for i in items)
    assert "cargador de la calle" in textos and "en casa" not in textos and "sillitas" not in textos


# --- «Ya he decidido» -------------------------------------------------------------------

def test_ya_he_decidido_cierra_la_ficha_y_se_puede_deshacer():
    r = cliente.post("/api/decision/llamada_01", json={"modelo": "aurea_brisa_lr", "comentario": "Nos quedamos con el Brisa"})
    assert r.status_code == 201
    html = cliente.get("/decision/llamada_01").text
    assert "Has elegido el Aurea Brisa Long Range" in html and "Cambiar de opinión" in html
    assert "★ Ha decidido" in cliente.get("/").text
    assert cliente.get("/api/decision/llamada_01").json()["modelo"] == "aurea_brisa_lr"
    assert cliente.delete("/api/decision/llamada_01").status_code == 204
    assert "Ya he decidido" in cliente.get("/decision/llamada_01").text


def test_solo_se_decide_entre_finalistas():
    assert cliente.post("/api/decision/llamada_01", json={"modelo": "aurea_nube"}).status_code == 422


def test_reiniciar_borra_votos_y_decision():
    cliente.post("/api/familia/llamada_01", json={"nombre": "Andrés", "modelo": "aurea_terra"})
    cliente.post("/api/decision/llamada_01", json={"modelo": "aurea_terra"})
    cliente.post("/api/fichas/llamada_01/reiniciar")
    assert cliente.get("/api/familia/llamada_01").json() == [] and cliente.get("/api/decision/llamada_01").json() is None
