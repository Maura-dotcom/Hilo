"""Design: dark bands next to white sections, and parts that unfold on demand."""

from fastapi.testclient import TestClient

from app.main import app


def test_siempre_claro_aunque_el_ordenador_este_en_modo_oscuro():
    """The white parts stay white: there is no automatic dark mode."""
    html = TestClient(app).get("/").text
    assert "prefers-color-scheme: dark" not in html
    assert "--papel: #ffffff" in html


def test_inicio_alterna_bandas_oscuras_y_secciones_blancas():
    html = TestClient(app).get("/").text
    assert html.count('class="banda-oscura') == 2               # hero and “Built to be trusted”
    assert "Built to be trusted" in html and 'data-cuenta="100"' in html
    es = TestClient(app).get("/?lang=es").text
    assert "Hecho para dar confianza" in es and "1</em> clic" in es


def test_la_decision_despliega_lo_largo_bajo_demanda():
    html = TestClient(app).get("/decision/llamada_01").text
    assert '<details class="desplegable comparacion">' in html    # the full table, folded
    assert 'class="checklist pliegue"' in html and "Show all 9" in html
    assert "Read more from the call" in html and 'class="arriba-btn"' in html
    assert 'class="progreso-lectura"' in html
    es = TestClient(app).get("/decision/llamada_01?lang=es").text
    assert "Ver las 9" in es and "Leer más de la llamada" in es and "Volver arriba" in es


def test_panel_con_video_compacto_y_columna_lateral_tranquila():
    html = TestClient(app).get("/panel/llamada_01").text
    assert "height: clamp(180px, 25vh, 250px)" in html            # the call no longer takes over the screen
    assert 'class="criterio ${c.importancia}' in html              # importance shown as a thin bar, not a red box
    assert "scrollbar-width: thin" in html                         # discreet scrollbars


def test_cada_persona_de_cada_llamada_tiene_voz_en_los_dos_idiomas():
    from hilo.transcripcion import leer, llamadas_disponibles, parsear
    from hilo.voces import VOCES

    for llamada in llamadas_disponibles():
        for linea in parsear(leer(llamada)):
            assert all(linea.hablante in VOCES[i] for i in ("en", "es")), (llamada, linea.hablante)


def test_el_panel_reproduce_las_voces_y_se_pueden_silenciar():
    cliente = TestClient(app)
    html = cliente.get("/panel/llamada_01").text
    assert 'id="sonido"' in html and ">Voices<" in html and 'data-ritmo="1"' in html
    lineas = cliente.get("/api/panel/llamada_01").json()["lineas"]
    assert lineas[0]["audio"] == "/voces/llamada_01/en/000.mp3"
    assert cliente.get("/api/panel/llamada_01?lang=es").json()["lineas"][0]["audio"] == "/voces/llamada_01/es/000.mp3"
    respuesta = cliente.get(lineas[0]["audio"])
    assert respuesta.status_code == 200 and respuesta.headers["content-type"] == "audio/mpeg"
