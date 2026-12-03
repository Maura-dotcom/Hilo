"""AI-generated voices for the demo calls.

Each line of each call has a short MP3 in ``app/voces/<call>/<language>/<nnn>.mp3``, made once with
Microsoft Edge's free neural voices (no API key, no cost) and kept in the repository. The panel plays them
in order, so the call sounds like a real one. Without the files, the panel simply plays the call silently.

To make them again (needs internet access to speech.platform.bing.com):

    uv run --with edge-tts python -m hilo.voces            # every call, English and Spanish
    uv run --with edge-tts python -m hilo.voces llamada_01 # only one call
"""

from __future__ import annotations

import asyncio
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from hilo.catalogo import RAIZ
from hilo.idioma import IDIOMAS, _, en_idioma
from hilo.transcripcion import leer, llamadas_disponibles, parsear

DIR_VOCES = RAIZ / "app" / "voces"

# One voice per person and language (voice, speed, pitch). British English, because the English
# texts use British words ("boot", "motorway"). Spain has one male voice, so Javier's is a little deeper.
VOCES: dict[str, dict[str, tuple[str, str, str]]] = {
    "en": {
        "Laura": ("en-GB-LibbyNeural", "+0%", "+0Hz"),
        "Marta": ("en-GB-SoniaNeural", "+0%", "+0Hz"),
        "Daniel": ("en-GB-RyanNeural", "+0%", "+0Hz"),
        "Javier": ("en-GB-ThomasNeural", "+0%", "+0Hz"),
        "Rubén": ("en-GB-ThomasNeural", "+0%", "-4Hz"),
    },
    "es": {
        "Laura": ("es-ES-XimenaNeural", "+0%", "+0Hz"),
        "Marta": ("es-ES-ElviraNeural", "+0%", "+0Hz"),
        "Daniel": ("es-ES-AlvaroNeural", "+0%", "+0Hz"),
        "Javier": ("es-ES-AlvaroNeural", "-4%", "-12Hz"),
        "Rubén": ("es-ES-AlvaroNeural", "+0%", "-6Hz"),
    },
}


def ruta_voz(llamada: str, idioma: str, indice: int) -> Path:
    return DIR_VOCES / llamada / idioma / f"{indice:03d}.mp3"


def url_voz(llamada: str, idioma: str, indice: int) -> str | None:
    """The address of a line's audio, or None if it hasn't been generated."""
    if ruta_voz(llamada, idioma, indice).is_file():
        return f"/voces/{llamada}/{idioma}/{indice:03d}.mp3"
    return None


async def _sintetizar(texto: str, voz: tuple[str, str, str], destino: Path) -> None:
    import edge_tts  # only needed to generate the files

    nombre, velocidad, tono = voz
    proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
    with tempfile.TemporaryDirectory() as tmp:
        crudo = Path(tmp) / "crudo.mp3"
        await edge_tts.Communicate(texto, nombre, rate=velocidad, pitch=tono, proxy=proxy).save(str(crudo))
        # Smaller files: mono, 32 kbps is plenty for a voice.
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(crudo), "-ac", "1", "-b:a", "32k", str(destino)], check=True)


async def generar(llamadas: list[str]) -> None:
    for llamada in llamadas:
        lineas = parsear(leer(llamada))
        for idioma in IDIOMAS:
            destino = DIR_VOCES / llamada / idioma
            destino.mkdir(parents=True, exist_ok=True)
            with en_idioma(idioma):
                for i, linea in enumerate(lineas):
                    voz = VOCES[idioma][linea.hablante]
                    await _sintetizar(_(linea.texto), voz, ruta_voz(llamada, idioma, i))
            print(f"{llamada} · {idioma}: {len(lineas)} lines")


if __name__ == "__main__":
    asyncio.run(generar(sys.argv[1:] or llamadas_disponibles()))
