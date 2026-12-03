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

Con el servidor en marcha, abre http://127.0.0.1:8000:

1. **Panel del experto** (`/panel/llamada_01`): pulsa «Empezar la llamada». La transcripción
   avanza como si fuera en directo, aparecen los criterios del cliente y los finalistas se
   van reduciendo. Al terminar, el experto revisa su recomendación y pulsa «Aprobar y enviar».
2. **Tu decisión** (`/decision/llamada_01`): la página que recibe el cliente. Antes de la
   aprobación muestra un aviso de borrador.

Las fichas aprobadas se guardan en `data/hilo.sqlite3` (fuera de Git). «Repetir la demo» las borra.
También puedes generarla como HTML suelto: `uv run python -m hilo.pagina` (se guarda en `salida/`).

Por defecto Hilo funciona en **modo simulado**: no llama a la API, no necesita clave y no
gasta nada (las respuestas del modelo salen de `data/evaluacion`). Así puedes ver todo el
sistema funcionando:

```bash
uv run python -m hilo.evaluacion             # extrae criterios de todas las llamadas y los compara
```

Para usar el modelo de verdad, pon `HILO_MODO=real` en `.env` e inicia sesión con
`ant auth login` (o pon tu `ANTHROPIC_API_KEY`). Lo extraído se guarda en `data/extraidos/` (fuera de Git).
Los tests no llaman a la API.

## Estructura

```
data/fichas/           3 modelos inventados de Aurea Motors (la única fuente de cifras)
data/transcripciones/  llamadas inventadas (incluye casos «trampa»)
data/evaluacion/       la ficha de decisión correcta de cada llamada, escrita a mano
hilo/modelos.py        FichaDecision, ModeloCoche… (Pydantic)
hilo/catalogo.py       carga y valida las fichas de producto
hilo/llm.py            cliente del modelo de lenguaje (siempre con salida estructurada)
hilo/simulado.py       modo simulado: respuestas guardadas, sin API ni gasto
hilo/extraccion.py     criterios del cliente desde la transcripción, validados y con un reintento
hilo/evaluacion.py     compara lo extraído con data/evaluacion
hilo/comparativa.py    finalistas y tabla con reglas: las cifras se copian de las fichas
hilo/pagina.py         genera la página «Tu decisión»
hilo/transcripcion.py  lee las transcripciones línea a línea
hilo/borrador.py       borrador de la ficha que revisa el experto
hilo/almacen.py        guarda las fichas en SQLite
app/main.py            API web (FastAPI)
app/templates/         inicio, panel del experto y «Tu decisión» (Jinja2)
conector_mcp/          servidor MCP (fase 4)
tests/                 pytest
```

## Estado

- [x] Fase 0 · Preparación: entorno, catálogo, 3 transcripciones y ficha de decisión
- [x] Fase 1 · El cerebro: extracción de criterios, comparativa y página «Tu decisión» (con modo simulado)
- [x] Fase 2 · Panel del experto
- [ ] Fase 3 · «Tu decisión»
- [ ] Fase 4 · Conector MCP
- [ ] Fase 5 · Pruebas y ajustes
- [ ] Fase 6 · Demo

Las tareas están en [Issues](../../issues) y cada fase tiene su hito.
