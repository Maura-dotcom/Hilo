"""API web de Hilo (FastAPI).

Arranca en local con:  uv run uvicorn app.main:app --reload
"""

from fastapi import FastAPI, HTTPException

from hilo.catalogo import cargar_catalogo
from hilo.modelos import ModeloCoche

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
