# Hilo

**The expert helps you decide. Hilo makes sure nothing is forgotten.**

Hilo turns a sales video call with an expert into a **decision page** the client takes away:
a personal page with what they need, their finalists compared with official figures and the
expert's recommendation in the expert's own words. From there they can ask questions, book the
test drive and go over everything with their AI assistant until they decide.

> **Personal project.** The Aurea Motors brand, the people and the data are fictional. The photos of the cars
> and of the people are AI-generated (`app/fotos`); they are not real people. Marta, Javier and Rubén are the
> clients; Laura and Daniel are the Aurea advisors.
> No official relationship with Onlive.ai.

![Hilo demo: live call, expert approval, “Your decision”, questions and test-drive booking](docs/video/demo.gif)

▶️ **[Watch the full 2-minute demo (MP4)](docs/video/demo.mp4)**

## The problem

When buying something expensive, like a car, the client talks to an expert, leaves convinced… and three
days later no longer remembers each model's range or why one was recommended. They start over, or they
don't come back. The conversation, the most valuable part of the sale, is lost when the call ends.

## How it works

![“Your decision”: the page the client gets after the call](docs/capturas/4_tu_decision.png)

| | |
|---|---|
| **1. During the call**<br>Hilo listens, notes what the client needs (with their exact words and the minute) and narrows the catalogue down to 2 or 3 finalists live. | ![Expert panel, live](docs/capturas/2_panel_en_directo.png) |
| **2. After the call**<br>The expert reviews the recommendation and the open questions and approves it with one click. Nothing reaches the client without their OK. | ![Review and send](docs/capturas/3_revisar_y_enviar.png) |
| **“Your decision”**<br>A one-sentence summary, what the client asked for in their own words (and whether the recommended car meets it), the expert's recommendation with the exact sentences said on the call, finalist cards with what each one meets and misses, the full table with official figures and **“What if…?”** to try changes without touching the page. | ![Your decision](docs/capturas/4_tu_decision.png) |
| **3. Days later**<br>The client asks on their page. If the answer is on the product sheets, Hilo answers right away. If not, it goes to the expert, who answers from their panel. | ![Ask Laura](docs/capturas/5_preguntar_a_laura.png) |
| **4. The next step**<br>They book the test drive (model, day and time) and the expert confirms it with a note. | ![Book a test drive](docs/capturas/6_reservar_prueba.png) |
| **5. Until they decide**<br>**What's changed since your call** (price drops, stock and offers on their finalists, simulated), the **real 5-year cost** with their own mileage (purchase, energy, insurance and maintenance) and a **test-drive checklist** made from what they said: “bring the car seats”, “have your husband drive it too”. | ![What's new and 5-year cost](docs/capturas/8_novedades_y_coste.png) |
| **6. Decide as a family**<br>Share the page with a link: everyone votes for their favourite and leaves a comment, and the expert sees it in their panel. Once they're sure, they press **“I've decided”** and the expert prepares the final offer. | ![Decide as a family and “I've decided”](docs/capturas/9_familia_y_decidido.png) |
| **7. With their AI assistant**<br>An MCP connector lets Claude (or another assistant) read their page: “why did Laura recommend the Brisa?”, “what if there were seven of us?”. | ![On a phone](docs/capturas/7_movil.png) |

### Three design rules

1. **Figures always come from the product sheets, never from the language model.** The model only
   extracts what the client needs. The finalists, the table and the answers are calculated with rules
   on `data/fichas`, and there are tests that fail if a figure appears that isn't on a sheet.
   The 5-year cost and the news use fictional Aurea data (`data/aurea`), and the page marks them as
   an estimate and as simulated.
2. **The expert approves everything that reaches the client.** The recommendation is theirs and is shown
   in their words. The AI connector doesn't show unapproved pages.
3. **It runs for free.** By default everything runs in *simulated mode*: no API key and no cost.

## Languages: English and Spanish

The whole interface is in **English by default**, with an **EN / ES** switch at the top of every page.
The choice is remembered in a cookie (`hilo_lang`), and `?lang=es` or `?lang=en` in any URL changes it.

The demo calls happened in Spanish, so their content (transcripts, the client's words, the advisor's
quotes) is stored in Spanish and translated when shown in English. Everything goes through one
function, `_()`, in [`hilo/idioma.py`](hilo/idioma.py):

| Catalogue | Translates | Used for |
|---|---|---|
| [`hilo/idiomas/es.json`](hilo/idiomas/es.json) | English → Spanish | Interface text, written in English in the code and templates |
| [`hilo/idiomas/en.json`](hilo/idiomas/en.json) | Spanish → English | Demo content: transcripts, quotes, open questions, recommendations |

Text with no entry, like a question typed by a client or a note from the advisor, is shown exactly as it
was written. Numbers, prices, dates and quotation marks follow each language (`€37,900` / `37.900 €`).
The MCP connector answers in English, or in Spanish with `HILO_IDIOMA=es`.

To translate a new text, wrap it in `_("...")` (in Python or a template) and add its Spanish version to
`es.json`. A test checks that every translation keeps the same `{placeholders}`.

> Code names (functions, variables, files, data fields and API routes) are kept in Spanish, as the
> project was started. Renaming them would touch every file and every saved record without changing
> anything a user sees.

## Try it in 2 minutes

### Windows (official Python)

You need [Python 3.12 or later](https://www.python.org/downloads/) and Git. In PowerShell:

```powershell
git clone https://github.com/Maura-dotcom/Hilo.git hilo
cd hilo
py -m venv .venv
.venv\Scripts\python -m pip install -e .
.venv\Scripts\python -m uvicorn app.main:app
```

Open **http://127.0.0.1:8000** (or **http://127.0.0.1:8000/?lang=es** in Spanish). To stop the server, press `Ctrl + C`.

To run the tests:

```powershell
.venv\Scripts\python -m pip install pytest httpx
.venv\Scripts\python -m pytest
```

### Mac or Linux (with [uv](https://docs.astral.sh/uv/))

```bash
uv sync
uv run uvicorn app.main:app --reload   # http://127.0.0.1:8000
uv run pytest
```

### Demo walkthrough

1. **Home**: pick Marta's call and open the **Expert panel**.
2. Press **Start**. The call plays as if it were live, **with AI voices** for the client and the advisor
   (the **Voices** button mutes them; “Fast” goes quicker). Hilo takes notes and the finalists change.
   Click a criterion to jump to the moment the client said it.
3. When it ends, review the recommendation and press **Approve and send “Your decision”**.
4. Open **Your decision** in another tab. Ask *“Will the pushchair fit in the boot?”* (Hilo answers)
   and *“Can you help me with insurance?”* (Laura answers from the panel).
5. Press **Book a test drive**, pick a day and time and confirm it from the panel.
6. **Replay the demo** (in the panel) puts everything back as it was.

There are three calls with different cases: Marta (torn between electric and hybrid), Javier (changes
his mind halfway through the call) and Rubén (asks for something that doesn't exist and tries to get a discount).

## Connector for the AI assistant (MCP)

`conector_mcp/servidor.py` uses the official MCP Python SDK and gives the assistant four read-only tools:

| Tool | What it does |
|---|---|
| `mi_decision` | What the client needs, finalists, the expert's recommendation, open questions and next step |
| `comparar_finalistas` | The comparison table with the figures from the official sheets |
| `ficha_modelo` | All the official figures of a model (“Terra”, “Aurea Nube”…) |
| `y_si_cambio` | Recalculates the finalists if a need changes, without touching the page or the recommendation |

Each connector belongs to **a single client** (`HILO_LLAMADA`) and only shows approved pages
(`HILO_MCP_VISTA_PREVIA=1` lets you try it with drafts).

**In Claude desktop (Windows)**: open Settings → Developer → Edit config and add this to
`claude_desktop_config.json`, with your folder's path and doubled backslashes:

```json
{
  "mcpServers": {
    "hilo": {
      "command": "C:\\path\\to\\hilo\\.venv\\Scripts\\python.exe",
      "args": ["C:\\path\\to\\hilo\\conector_mcp\\servidor.py"],
      "env": { "HILO_LLAMADA": "llamada_01", "HILO_MCP_VISTA_PREVIA": "1", "HILO_IDIOMA": "en" }
    }
  }
}
```

Quit Claude completely (also from the icon next to the clock), open it again and ask:
*“Which car did Laura recommend and why?”* or *“What if there were seven of us at home?”*.

## How it's built

- **Python 3.12**, **FastAPI**, **Pydantic v2**, **Jinja2** and **SQLite**: no database to install.
- **Extraction with the language model** (Anthropic SDK) with structured output validated with
  Pydantic, plus one retry. In simulated mode the answers come from `data/evaluacion`.
  With `HILO_MODO=real` it uses the API.
- **Rule-based comparison** (`hilo/comparativa.py`): rules out what misses a must-have, scores the
  rest and explains why each model is out.
- **MCP** with the official Python SDK (`MCPServer`, stdio transport).
- **Languages**: English by default and Spanish, with one translation function and two catalogues (see above).
- **AI voices** for the demo calls: one voice per person and language, made once with Microsoft Edge's free
  neural voices (no key, no cost) and saved as small MP3s in `app/voces`. To make them again:
  `uv run --with edge-tts python -m hilo.voces` ([`hilo/voces.py`](hilo/voces.py)).
- **Tests**: over 140 pytest tests on GitHub Actions. They include “zero made-up figures” tests, both
  languages, and an evaluation of the extraction against hand-written records (`python -m hilo.evaluacion`).

```
data/fichas/           3 made-up Aurea Motors models (the only source of figures)
data/transcripciones/  3 made-up calls (in Spanish), with “trap” cases
data/evaluacion/       the correct decision record for each call, written by hand
hilo/                  extraction, comparison, page, questions, bookings, storage (SQLite) and languages
hilo/idiomas/          translation catalogues (es.json, en.json)
app/                   web: home, expert panel and “Your decision” (FastAPI + Jinja2)
app/voces/             the AI voices of each call line, in English and Spanish
conector_mcp/          MCP connector for the client's AI assistant
tests/                 pytest
docs/                  screenshots, the demo video and the script that records it
```

## Status

- [x] Expert panel with the “live” call, criteria and finalists
- [x] Expert approval and the “Your decision” page
- [x] Ask the expert, with instant answers from the product sheets
- [x] Book the test drive and confirm it from the panel
- [x] MCP connector for the AI assistant
- [x] Decide as a family, what's new, 5-year cost, test-drive checklist and “I've decided”
- [x] English by default, with a Spanish switch
- [ ] Real clips from the call in “Key moments” (simulated for now)
- [ ] Try the extraction with the real model (`HILO_MODO=real`)

The video is recorded automatically with Playwright: [docs/video](docs/video/README.md).

---

Maura's personal project. Fictional brand, people and data. No official relationship with Onlive.ai.
