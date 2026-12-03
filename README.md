# Hilo

**El experto ayuda a decidir. Hilo se encarga de que nada se olvide.**

Hilo convierte la videollamada de venta con un experto en una **ficha de decisión** que el
cliente se lleva: una página personal con lo que necesita, sus finalistas comparados con cifras
oficiales y la recomendación del experto con sus palabras. Desde ahí puede preguntar dudas,
reservar la prueba de conducción y consultarlo todo con su asistente de IA hasta que decide.

> **Proyecto personal.** La marca Aurea Motors, las personas y los datos son ficticios. Las fotos de los
> coches están generadas con IA (`app/fotos`). Las personas se ven con un avatar con su inicial: en Hilo
> solo el asistente es una IA. Marta, Javier y Rubén son los clientes; Laura y Daniel, los asesores de Aurea.
> Sin relación oficial con Onlive.ai.

![Demo de Hilo: llamada en directo, aprobación del experto, «Tu decisión», preguntas y reserva de la prueba](docs/video/demo.gif)

▶️ **[Ver la demo completa en 2 minutos (MP4)](docs/video/demo.mp4)**

## El problema

En una compra cara, como un coche, el cliente habla con un experto, sale convencido… y a los tres
días ya no recuerda qué autonomía tenía cada modelo ni por qué le recomendaron uno. Vuelve a
empezar, o no vuelve. La conversación, que es lo más valioso de la venta, se pierde al colgar.

## Cómo funciona

![«Tu decisión»: la página que recibe el cliente después de la llamada](docs/capturas/4_tu_decision.png)

| | |
|---|---|
| **1. Durante la llamada**<br>Hilo escucha, anota lo que necesita el cliente (con su frase literal y el minuto) y reduce el catálogo a 2 o 3 finalistas en directo. | ![Panel del experto en directo](docs/capturas/2_panel_en_directo.png) |
| **2. Al colgar**<br>El experto revisa la recomendación y las dudas pendientes y lo aprueba con un clic. Nada llega al cliente sin su visto bueno. | ![Revisar y enviar](docs/capturas/3_revisar_y_enviar.png) |
| **«Tu decisión»**<br>Un resumen en una frase, lo que el cliente pidió con sus propias palabras (y si el recomendado lo cumple), la recomendación del experto con las frases literales que dijo en la llamada, tarjetas de finalistas con lo que cumplen y lo que no, la tabla completa con cifras oficiales y **«¿Y si…?»** para probar cambios sin tocar la ficha. | ![Tu decisión](docs/capturas/4_tu_decision.png) |
| **3. Días después**<br>El cliente pregunta en su página. Si la respuesta está en las fichas, Hilo contesta al momento. Si no, le llega al experto, que responde desde su panel. | ![Preguntar a Laura](docs/capturas/5_preguntar_a_laura.png) |
| **4. El siguiente paso**<br>Reserva la prueba de conducción (modelo, día y hora) y el experto la confirma con una nota. | ![Reservar prueba](docs/capturas/6_reservar_prueba.png) |
| **5. Hasta que decide**<br>**Qué ha cambiado desde tu llamada** (bajadas de precio, unidades y ofertas de sus finalistas, simuladas), **coste real a 5 años** con sus km (compra, energía, seguro y mantenimiento) y una **lista para la prueba** hecha con lo que contó: «lleva las sillitas», «que conduzca también tu marido». | ![Novedades y coste a 5 años](docs/capturas/8_novedades_y_coste.png) |
| **6. Decidir en familia**<br>Comparte la página con un enlace: cada uno vota su favorito y deja un comentario, y el experto lo ve en su panel. Cuando lo tiene claro, pulsa **«Ya he decidido»** y el experto prepara la oferta final. | ![Decidir en familia y «Ya he decidido»](docs/capturas/9_familia_y_decidido.png) |
| **7. Con su asistente de IA**<br>Un conector MCP deja que Claude (u otro asistente) consulte su ficha: «¿por qué me recomendó Laura el Brisa?», «¿y si fuéramos siete?». | ![En el móvil](docs/capturas/7_movil.png) |

### Tres reglas de diseño

1. **Las cifras salen siempre de las fichas de producto, nunca del modelo de lenguaje.** El modelo
   solo extrae lo que el cliente necesita. Los finalistas, la tabla y las respuestas se calculan con
   reglas sobre `data/fichas`, y hay tests que fallan si aparece una cifra que no está en una ficha.
   El coste a 5 años y las novedades usan datos ficticios de Aurea (`data/aurea`) y la página los
   marca como estimación y como simulados.
2. **El experto aprueba todo lo que llega al cliente.** La recomendación es suya y se muestra con sus
   palabras. El conector de IA no enseña fichas sin aprobar.
3. **Funciona sin gastar.** Por defecto todo corre en *modo simulado*: sin clave de API y sin coste.

## Probarlo en 2 minutos

### Windows (Python oficial)

Necesitas [Python 3.12 o superior](https://www.python.org/downloads/) y Git. En PowerShell:

```powershell
git clone https://github.com/Maura-dotcom/Hilo.git hilo
cd hilo
py -m venv .venv
.venv\Scripts\python -m pip install -e .
.venv\Scripts\python -m uvicorn app.main:app
```

Abre **http://127.0.0.1:8000**. Para parar el servidor, pulsa `Ctrl + C`.

Para pasar los tests:

```powershell
.venv\Scripts\python -m pip install pytest httpx
.venv\Scripts\python -m pytest
```

### Mac o Linux (con [uv](https://docs.astral.sh/uv/))

```bash
uv sync
uv run uvicorn app.main:app --reload   # http://127.0.0.1:8000
uv run pytest
```

### Recorrido de la demo

1. **Inicio**: elige la llamada de Marta y abre el **Panel del experto**.
2. Pulsa **Empezar** (en «Rápida» va más deprisa). La llamada avanza como si fuera en directo, Hilo anota
   y los finalistas cambian. Pulsa un criterio para saltar al momento en que el cliente lo dijo.
3. Al terminar, revisa la recomendación y pulsa **Aprobar y enviar «Tu decisión»**.
4. Abre **Tu decisión** en otra pestaña. Pregunta *«¿Cabe el carrito en el maletero?»* (contesta Hilo)
   y *«¿Me ayudáis con el seguro?»* (contesta Laura desde el panel).
5. Pulsa **Reservar prueba**, elige día y hora y confírmalo desde el panel.
6. **Repetir la demo** (en el panel) lo deja todo como al principio.

Hay tres llamadas, con casos distintos: Marta (dudas entre eléctrico e híbrido), Javier (cambia de
opinión a mitad de llamada) y Rubén (pide algo que no existe e intenta sacar un descuento).

## Conector para el asistente de IA (MCP)

`conector_mcp/servidor.py` usa el SDK oficial de MCP para Python y da al asistente cuatro
herramientas de solo lectura:

| Herramienta | Qué hace |
|---|---|
| `mi_decision` | Lo que necesita el cliente, finalistas, recomendación del experto, dudas y siguiente paso |
| `comparar_finalistas` | La tabla comparativa con las cifras de las fichas oficiales |
| `ficha_modelo` | Todos los datos oficiales de un modelo («Terra», «Aurea Nube»…) |
| `y_si_cambio` | Recalcula los finalistas si cambia una necesidad, sin tocar la ficha ni la recomendación |

Cada conector es de **un solo cliente** (`HILO_LLAMADA`) y solo enseña fichas aprobadas
(`HILO_MCP_VISTA_PREVIA=1` permite probar con borradores).

**En Claude escritorio (Windows)**: abre Configuración → Desarrollador → Editar configuración y añade
esto a `claude_desktop_config.json`, con la ruta de tu carpeta y las barras duplicadas:

```json
{
  "mcpServers": {
    "hilo": {
      "command": "C:\\ruta\\a\\hilo\\.venv\\Scripts\\python.exe",
      "args": ["C:\\ruta\\a\\hilo\\conector_mcp\\servidor.py"],
      "env": { "HILO_LLAMADA": "llamada_01", "HILO_MCP_VISTA_PREVIA": "1" }
    }
  }
}
```

Cierra Claude del todo (también desde el icono junto al reloj), ábrelo y pregunta:
*«¿Qué coche me recomendó Laura y por qué?»* o *«¿Y si fuéramos siete en casa?»*.

## Cómo está hecho

- **Python 3.12**, **FastAPI**, **Pydantic v2**, **Jinja2** y **SQLite**: sin base de datos que instalar.
- **Extracción con el modelo de lenguaje** (SDK de Anthropic) con salida estructurada y validada
  con Pydantic, más un reintento. En modo simulado, las respuestas salen de `data/evaluacion`.
  Con `HILO_MODO=real` usa la API.
- **Comparativa por reglas** (`hilo/comparativa.py`): descarta lo que no cumple un imprescindible,
  puntúa el resto y explica por qué cada modelo queda fuera.
- **MCP** con el SDK oficial de Python (`MCPServer`, transporte stdio).
- **Pruebas**: más de 100 tests con pytest en GitHub Actions. Incluyen tests de «cero cifras
  inventadas» y una evaluación de la extracción contra fichas escritas a mano
  (`python -m hilo.evaluacion`).

```
data/fichas/           3 modelos inventados de Aurea Motors (la única fuente de cifras)
data/transcripciones/  3 llamadas inventadas, con casos «trampa»
data/evaluacion/       la ficha de decisión correcta de cada llamada, escrita a mano
hilo/                  extracción, comparativa, ficha, preguntas, reservas y almacén (SQLite)
app/                   web: inicio, panel del experto y «Tu decisión» (FastAPI + Jinja2)
conector_mcp/          conector MCP para el asistente de IA del cliente
tests/                 pytest
docs/                  capturas, vídeo de la demo y el script que lo graba
```

## Estado

- [x] Panel del experto con la llamada «en directo», criterios y finalistas
- [x] Aprobación del experto y página «Tu decisión»
- [x] Preguntar al experto, con respuesta al momento desde las fichas
- [x] Reservar la prueba de conducción y confirmarla desde el panel
- [x] Conector MCP para el asistente de IA
- [x] Decidir en familia, novedades, coste a 5 años, lista para la prueba y «Ya he decidido»
- [ ] Clips reales de la llamada en «Momentos clave» (ahora son simulados)
- [ ] Probar la extracción con el modelo real (`HILO_MODO=real`)

El vídeo se graba solo con Playwright: [docs/video](docs/video/README.md).

---

Proyecto personal de Maura. Marca, personas y datos ficticios. Sin relación oficial con Onlive.ai.
