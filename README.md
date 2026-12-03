# Hilo

Hilo convierte la videollamada con un experto en una ficha de decisión
que no se pierde: el cliente se lleva todo lo hablado en una página
personal y su asistente de IA puede consultarla.

> Proyecto personal. Marca y datos ficticios. Sin relación oficial con Onlive.ai.

## El problema

El cliente de una compra cara (un coche, por ejemplo) no sabe cómo decidirse y,
tras hablar con un experto, olvida casi todo. La marca tampoco hace un buen
seguimiento. Hilo se encarga de que nada se olvide: el experto ayuda a decidir
y la ficha de decisión acompaña al cliente hasta que decide.

## Cómo funciona

1. **Durante la llamada**: un panel recoge los criterios del cliente y reduce las opciones a 2 o 3 finalistas.
2. **Al colgar**: el experto aprueba la ficha y el cliente recibe la página «Tu decisión».
3. **Días después**: la página responde dudas nuevas y su asistente de IA la consulta mediante un conector MCP.
4. **Cuando vuelve**: el experto retoma el hilo y nadie repite nada.

Dos reglas: **las cifras salen siempre de las fichas de producto, nunca del
modelo de lenguaje**, y **el experto aprueba todo lo que llega al cliente**.

## Ejecutarlo

Necesitas [uv](https://docs.astral.sh/uv/).

```bash
uv sync                                  # instala dependencias
uv run pytest                            # ejecuta las pruebas
uv run uvicorn app.main:app --reload     # API en http://127.0.0.1:8000/docs
```

Con el servidor en marcha, la página «Tu decisión» de cada llamada está en
http://127.0.0.1:8000/decision/llamada_01 (prueba también `llamada_02` y `llamada_03`).
También puedes generarla como HTML suelto: `uv run python -m hilo.pagina` (se guarda en `salida/`).

Copia `.env.example` como `.env` y añade tu clave cuando empieces a usar el modelo de lenguaje.

## Estructura

```
data/fichas/           3 modelos inventados de Aurea Motors (la única fuente de cifras)
data/transcripciones/  llamadas inventadas (incluye casos «trampa»)
data/evaluacion/       la ficha de decisión correcta de cada llamada, escrita a mano
hilo/modelos.py        FichaDecision, ModeloCoche… (Pydantic)
hilo/catalogo.py       carga y valida las fichas de producto
hilo/comparativa.py    finalistas y tabla con reglas: las cifras se copian de las fichas
hilo/pagina.py         genera la página «Tu decisión»
app/main.py            API web (FastAPI)
app/templates/         plantilla de «Tu decisión» (Jinja2, pensada para el móvil)
conector_mcp/          servidor MCP (fase 4)
tests/                 pytest
```

## Estado

- [x] Fase 0 · Preparación: entorno, catálogo, 3 transcripciones y ficha de decisión
- [ ] Fase 1 · El cerebro: extracción de criterios y comparativa
- [ ] Fase 2 · Panel del experto
- [ ] Fase 3 · «Tu decisión»
- [ ] Fase 4 · Conector MCP
- [ ] Fase 5 · Pruebas y ajustes
- [ ] Fase 6 · Demo

Las tareas están en [Issues](../../issues) y cada fase tiene su hito.
