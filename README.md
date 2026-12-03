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

3. **Preguntar a Laura** (en «Tu decisión»): el cliente escribe una duda. Si la respuesta está en las
   fichas oficiales (precio, autonomía, maletero, carga…), Hilo contesta al momento con esas cifras.
   La pregunta llega siempre al panel del experto, que puede responder y el cliente lo ve en su página.
   Prueba con *«¿Cabe el carrito en el maletero?»* y *«¿Me ayudáis con el seguro?»*.

4. **Reservar prueba** (en «Tu decisión»): el cliente elige modelo, día y hora (o solo el modelo si
   el siguiente paso es un presupuesto). La solicitud llega al panel del experto, que la confirma con
   una nota, y el cliente ve «Confirmada» en su página.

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

## Conector para el asistente de IA (MCP)

El cliente puede preguntar a su asistente de IA (Claude escritorio, por ejemplo) por su
decisión días después de la llamada: «¿por qué me recomendó Laura el Brisa?», «¿y si
fuéramos siete?». El conector (`conector_mcp/servidor.py`) le da cuatro herramientas,
todas de solo lectura y sin llamadas a la API:

| Herramienta | Qué hace |
|---|---|
| `mi_decision` | Lo que necesita el cliente, finalistas, recomendación del experto, dudas y siguiente paso |
| `comparar_finalistas` | La tabla comparativa con las cifras de las fichas oficiales |
| `ficha_modelo` | Todos los datos oficiales de un modelo («Terra», «Aurea Nube»…) |
| `y_si_cambio` | Recalcula los finalistas si cambia una necesidad, sin tocar la ficha ni la recomendación |

Las reglas de Hilo se mantienen: **solo enseña fichas que el experto ya aprobó** y cada
conector es de **un solo cliente** (`HILO_LLAMADA`, por defecto `llamada_01`).

### Conectarlo a Claude escritorio en Windows

1. Instala Hilo en tu entorno virtual (una vez), desde la carpeta del repositorio:

   ```powershell
   .venv\Scripts\python -m pip install -e .
   ```

2. Aprueba una ficha: arranca la web (`.venv\Scripts\python -m uvicorn app.main:app`),
   abre `http://127.0.0.1:8000/panel/llamada_01`, pulsa «Saltar al final» y «Aprobar y enviar».

3. En Claude escritorio ve a **Configuración → Desarrollador → Editar configuración**. Se abre
   `claude_desktop_config.json`; añade esto (cambia la ruta por la de tu repositorio y usa
   barras dobles `\\`):

   ```json
   {
     "mcpServers": {
       "hilo": {
         "command": "C:\\Users\\TU_USUARIO\\hilo\\.venv\\Scripts\\python.exe",
         "args": ["C:\\Users\\TU_USUARIO\\hilo\\conector_mcp\\servidor.py"],
         "env": { "HILO_LLAMADA": "llamada_01" }
       }
     }
   }
   ```

4. Cierra Claude escritorio del todo (también desde el icono de la bandeja) y ábrelo otra vez.
   En el chat, el conector «hilo» aparece en el menú de herramientas. Prueba:
   *«¿Qué coche me recomendó Laura y por qué?»* o *«¿Y si necesitáramos siete plazas?»*.

Para probarlo sin aprobar la ficha, añade `"HILO_MCP_VISTA_PREVIA": "1"` en `env`: el
asistente verá el borrador marcado como «vista previa». Con `"HILO_LLAMADA": "llamada_02"`
eres Javier en vez de Marta.

En Mac o Linux es igual con `.venv/bin/python`. También puedes inspeccionarlo con
`npx @modelcontextprotocol/inspector .venv/bin/python conector_mcp/servidor.py`.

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
hilo/almacen.py        guarda las fichas y las preguntas del cliente en SQLite
hilo/reservas.py       reservar prueba, pedir presupuesto o volver a hablar (huecos y validación)
hilo/preguntas.py      respuestas al momento con las cifras de las fichas (sin API)
app/main.py            API web (FastAPI)
app/templates/         inicio, panel del experto y «Tu decisión» (Jinja2)
conector_mcp/          conector MCP: el asistente de IA del cliente consulta su ficha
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
