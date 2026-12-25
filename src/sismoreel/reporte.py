"""Arma el reporte HTML: un solo archivo que se abre sin internet."""
from __future__ import annotations

import base64
import html
import json
import mimetypes
import os
from importlib.resources import files
from pathlib import Path

from .puntaje import NOMBRES, UMBRAL, a_json

INCRUSTAR_MB = 40
QUE_MIDE = {
    "novedad": "Tiempo desde el último corte o rótulo nuevo",
    "movimiento": "Cuánto se desplaza la imagen",
    "audio": "Volumen y golpes de sonido",
    "texto": "Tamaño del texto fijo y cuánto lleva igual",
    "foco": "Si la mirada tiene un solo lugar a donde ir",
    "contraste": "Diferencia entre luces y sombras",
}


def _fuente(video: Path, destino: Path) -> str:
    if video.stat().st_size <= INCRUSTAR_MB * 1024 ** 2:
        tipo = mimetypes.guess_type(video.name)[0] or "video/mp4"
        return f"data:{tipo};base64,{base64.b64encode(video.read_bytes()).decode()}"
    try:
        return Path(os.path.relpath(video.resolve(), destino.resolve().parent)).as_posix()
    except ValueError:                     # en Windows, otro disco
        return video.resolve().as_uri()


def escribir(resultados: list[tuple[Path, dict]], destino: Path) -> Path:
    datos = {"nombres": NOMBRES, "que": QUE_MIDE, "umbral": UMBRAL,
             "videos": [{"nombre": v.name, "video": _fuente(v, destino), **a_json(r)} for v, r in resultados]}
    titulo = resultados[0][0].name if len(resultados) == 1 else "Comparación de versiones"
    crudo = json.dumps(datos, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    pagina = files("sismoreel").joinpath("reporte.html").read_text(encoding="utf-8")
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(pagina.replace("__TITULO__", html.escape(titulo)).replace("__DATOS__", crudo), encoding="utf-8")
    return destino
