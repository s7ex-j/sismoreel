"""Nota de contenido: qué tan parecido es el arranque a los videos que retienen.

CLIP resume lo que se ve en cada uno de los primeros 5 segundos y un modelo lineal, entrenado
con 709 videos de SnapUGC, lo convierte en una posición frente a 291 videos que no vio.
Solo mira la imagen: no oye ni entiende la historia. Ver docs/RESULTADOS.md.
"""
from __future__ import annotations

import subprocess
from functools import lru_cache
from importlib.resources import files
from pathlib import Path

import imageio_ffmpeg
import numpy as np

from .senales import ErrorVideo

SEGUNDOS = 5                 # la ventana que mide el ECR
CLIP = "openai/clip-vit-base-patch16"


class Clip:
    def __init__(self):
        import torch
        from transformers import CLIPVisionModelWithProjection
        self.torch = torch
        self.equipo = "cuda" if torch.cuda.is_available() else "cpu"
        self.modelo = CLIPVisionModelWithProjection.from_pretrained(CLIP).to(self.equipo).eval()

    def video(self, ruta: Path) -> np.ndarray:
        """Una huella de 512 números por segundo, siempre 5 (repite la última si el video es corto)."""
        crudo = subprocess.run(
            [imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-i", str(ruta), "-t", str(SEGUNDOS), "-vf",
             "fps=1,scale=224:224:force_original_aspect_ratio=increase:flags=bicubic,crop=224:224",
             "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
        n = min(SEGUNDOS, len(crudo) // (224 * 224 * 3))
        if n == 0:
            raise ErrorVideo("sin cuadros para CLIP")
        x = np.frombuffer(crudo[:n * 224 * 224 * 3], np.uint8).reshape(n, 224, 224, 3).astype(np.float32) / 255
        x = (x - [0.48145466, 0.4578275, 0.40821073]) / [0.26862954, 0.26130258, 0.27577711]
        t = self.torch.from_numpy(x.transpose(0, 3, 1, 2).astype(np.float32)).to(self.equipo)
        with self.torch.inference_mode():
            e = self.modelo(pixel_values=t).image_embeds.float().cpu().numpy()
        e /= np.linalg.norm(e, axis=1, keepdims=True)
        return np.concatenate([e, np.repeat(e[-1:], SEGUNDOS - n, axis=0)]).astype(np.float16)


@lru_cache(maxsize=1)
def _clip() -> Clip:
    return Clip()


@lru_cache(maxsize=1)
def _modelo() -> dict[str, np.ndarray]:
    with files("sismoreel").joinpath("contenido.npz").open("rb") as f, np.load(f) as z:
        return {k: z[k] for k in z.files}


def disponible() -> bool:
    try:
        import torch  # noqa: F401
        import transformers  # noqa: F401
    except ImportError:
        return False
    return True


def puesto(huella: np.ndarray) -> float:
    """De cada 100 videos de referencia, a cuántos supera."""
    m, h = _modelo(), huella.astype(np.float64)
    valor = float(np.concatenate([h[0], h.mean(0)]) @ m["pesos"] + m["sesgo"])
    return 100 * float(np.searchsorted(m["referencia"], valor)) / len(m["referencia"])


def evaluar(ruta: Path) -> float:
    return puesto(_clip().video(ruta))
