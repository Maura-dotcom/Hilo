"""Rebuilds the sound of the demo video: the AI voices that played, at the moment they played.

Playwright records the screen but not the sound, so grabar_demo.js writes ``voces.json`` (when each
voice started, paused or ended) and this script mixes those clips into ``voces.m4a``, as long as the video.

    python docs/video/mezclar_voces.py [output_folder]
"""

import json
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse

RAIZ = Path(__file__).resolve().parents[2]
SALIDA = Path(sys.argv[1] if len(sys.argv) > 1 else "salida/video")


def duracion(ruta: Path) -> float:
    salida = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(ruta)],
                            capture_output=True, text=True, check=True)
    return float(salida.stdout)


def tramos(eventos: list[dict]) -> list[dict]:
    """Each "play" becomes a piece of a clip, until the next pause or end (or the end of the clip)."""
    piezas = []
    for i, e in enumerate(eventos):
        if e["ev"] != "play":
            continue
        archivo = RAIZ / "app" / urlparse(e["src"]).path.lstrip("/")
        resto = (duracion(archivo) - e["desde"]) / e["ritmo"]
        fin = next((f["t"] for f in eventos[i + 1:] if f["src"] == e["src"] and f["ev"] in ("pause", "ended")), None)
        largo = min(resto, (fin - e["t"]) / 1000) if fin else resto
        if largo > 0.05:
            piezas.append({"archivo": archivo, "desde": e["desde"], "ritmo": e["ritmo"], "en": e["t"] / 1000, "largo": largo})
    return piezas


def mezclar() -> Path:
    eventos = json.loads((SALIDA / "voces.json").read_text(encoding="utf-8"))
    piezas = tramos(eventos)
    video = SALIDA / "demo.webm"
    total = duracion(video)
    destino = SALIDA / "voces.m4a"
    entradas, filtros = [], []
    for n, p in enumerate(piezas):
        entradas += ["-ss", f"{p['desde']:.3f}", "-i", str(p["archivo"])]
        ms = int(p["en"] * 1000)
        filtros.append(f"[{n}:a]atempo={p['ritmo']},atrim=0:{p['largo']:.3f},adelay={ms}|{ms}[a{n}]")
    mezcla = "".join(f"[a{n}]" for n in range(len(piezas)))
    filtros.append(f"{mezcla}amix=inputs={len(piezas)}:normalize=0,apad,atrim=0:{total:.3f}[voz]")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *entradas, "-filter_complex", ";".join(filtros),
                    "-map", "[voz]", "-ac", "1", "-c:a", "aac", "-b:a", "64k", str(destino)], check=True)
    print(f"{destino}: {len(piezas)} voice clips over {total:.0f} s")
    return destino


if __name__ == "__main__":
    mezclar()
