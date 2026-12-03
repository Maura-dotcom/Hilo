"""Cliente del modelo de lenguaje (API de Claude).

Todo el proyecto habla con el modelo a través de ``pedir_estructurado``:
siempre con salida estructurada (un modelo Pydantic), nunca con texto libre.

Por defecto funciona en modo simulado (``HILO_MODO=simulado``): no llama a la API,
no necesita clave y no gasta nada. Con ``HILO_MODO=real`` usa la API de verdad;
credenciales: ``ant auth login`` en tu máquina, o ``ANTHROPIC_API_KEY`` en ``.env``.
"""

from __future__ import annotations

import os
from typing import Any, Protocol, TypeVar

from dotenv import load_dotenv
from pydantic import BaseModel

MODELO_POR_DEFECTO = "claude-opus-5-5"

# Modelos que admiten el reenvío automático a otro modelo si el primero
# rechaza la petición (beta "server-side fallback").
_ADMITEN_FALLBACK = {"claude-opus-5-5", "claude-opus-5", "claude-sonnet-5-5", "claude-fable-5-2", "claude-fable-5-1"}
_BETA_FALLBACK = "server-side-fallback-2026-07-01"

T = TypeVar("T", bound=BaseModel)


class ErrorLLM(RuntimeError):
    """El modelo no devolvió una respuesta utilizable."""


class ClienteLLM(Protocol):
    """Lo mínimo que usamos del SDK. En los tests se sustituye por un falso."""

    beta: Any


def modelo_configurado() -> str:
    load_dotenv()
    return os.environ.get("HILO_MODELO_LLM") or MODELO_POR_DEFECTO


def modo() -> str:
    """«simulado» (por defecto, gratis) o «real» (llama a la API y gasta tokens)."""
    load_dotenv()
    valor = (os.environ.get("HILO_MODO") or "simulado").strip().lower()
    if valor not in ("simulado", "real"):
        raise ValueError(f"HILO_MODO debe ser «simulado» o «real», no «{valor}»")
    return valor


def crear_cliente() -> ClienteLLM:
    if modo() == "simulado":
        from hilo.simulado import ClienteSimulado

        return ClienteSimulado()

    import anthropic

    return anthropic.Anthropic()


def pedir_estructurado(
    cliente: ClienteLLM,
    *,
    sistema: str,
    mensajes: list[dict[str, Any]],
    formato: type[T],
    modelo: str | None = None,
    max_tokens: int = 16000,
) -> T:
    """Pide al modelo una respuesta con el formato ``formato`` y la devuelve validada."""
    modelo = modelo or modelo_configurado()
    extra: dict[str, Any] = {}
    if modelo in _ADMITEN_FALLBACK:
        extra = {"betas": [_BETA_FALLBACK], "fallbacks": "default"}

    respuesta = cliente.beta.messages.parse(
        model=modelo,
        max_tokens=max_tokens,
        system=sistema,
        messages=mensajes,
        output_format=formato,
        **extra,
    )

    if respuesta.stop_reason == "refusal":
        raise ErrorLLM("el modelo rechazó la petición")
    if respuesta.stop_reason == "max_tokens":
        raise ErrorLLM("la respuesta se cortó por max_tokens")
    if respuesta.parsed_output is None:
        raise ErrorLLM("la respuesta no trae el formato pedido")
    return respuesta.parsed_output
