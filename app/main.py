"""API web de Hilo (FastAPI).

Arranca en local con:  uv run uvicorn app.main:app --reload
"""

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse

from hilo.catalogo import cargar_catalogo
from hilo.modelos import ModeloCoche
from hilo.pagina import DIR_FICHAS_DECISION, cargar_ficha, generar_html

app = FastAPI(
    title="Hilo",
    description="La videollamada con un experto, convertida en una ficha de decisión.",
    version="0.1.0",
)

catalogo = cargar_catalogo()


@app.get("/")
def hola() -> dict[str, str]:
    return {"mensaje": "Hola, soy Hilo"}


@app.get("/modelos")
def listar_modelos() -> list[ModeloCoche]:
    return list(catalogo.values())


@app.get("/modelos/{modelo_id}")
def ver_modelo(modelo_id: str) -> ModeloCoche:
    if modelo_id not in catalogo:
        raise HTTPException(status_code=404, detail="Modelo no encontrado")
    return catalogo[modelo_id]


@app.get("/decision/{nombre}", response_class=HTMLResponse)
def tu_decision(nombre: str) -> str:
    """Página «Tu decisión». En el prototipo, las fichas están en data/evaluacion."""
    if not (DIR_FICHAS_DECISION / f"{nombre}.json").is_file() or "/" in nombre:
        raise HTTPException(status_code=404, detail="Decisión no encontrada")
    return generar_html(cargar_ficha(nombre), catalogo)
