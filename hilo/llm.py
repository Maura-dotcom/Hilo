"""Language model client (Claude API).

The whole project talks to the model through ``pedir_estructurado``:
always with structured output (a Pydantic model), never free text.

By default it runs in simulated mode (``HILO_MODO=simulado``): it doesn't call the API,
needs no key and costs nothing. With ``HILO_MODO=real`` it uses the real API;
credentials: ``ant auth login`` on your machine, or ``ANTHROPIC_API_KEY`` in ``.env``.
"""

from __future__ import annotations

import os
from typing import Any, Protocol, TypeVar

from dotenv import load_dotenv
from pydantic import BaseModel

MODELO_POR_DEFECTO = "claude-opus-5-5"

# Models that support automatic retry on another model if the first one
# refuses the request ("server-side fallback" beta).
_ADMITEN_FALLBACK = {"claude-opus-5-5", "claude-opus-5", "claude-sonnet-5-5", "claude-fable-5-2", "claude-fable-5-1"}
_BETA_FALLBACK = "server-side-fallback-2026-07-01"

T = TypeVar("T", bound=BaseModel)


class ErrorLLM(RuntimeError):
    """The model did not return a usable answer."""


class ClienteLLM(Protocol):
    """The minimum we use from the SDK. Tests replace it with a fake."""

    beta: Any


def modelo_configurado() -> str:
    load_dotenv()
    return os.environ.get("HILO_MODELO_LLM") or MODELO_POR_DEFECTO


def modo() -> str:
    """\"simulado\" (default, free) or \"real\" (calls the API and spends tokens)."""
    load_dotenv()
    valor = (os.environ.get("HILO_MODO") or "simulado").strip().lower()
    if valor not in ("simulado", "real"):
        raise ValueError(f"HILO_MODO must be \"simulado\" or \"real\", not \"{valor}\"")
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
    """Asks the model for an answer in the ``formato`` format and returns it validated."""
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
        raise ErrorLLM("the model refused the request")
    if respuesta.stop_reason == "max_tokens":
        raise ErrorLLM("the answer was cut off by max_tokens")
    if respuesta.parsed_output is None:
        raise ErrorLLM("the answer does not have the requested format")
    return respuesta.parsed_output
