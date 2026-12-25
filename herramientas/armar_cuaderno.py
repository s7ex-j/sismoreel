"""Crea el cuaderno de Colab con el código de sismoreel dentro , así funciona aunque el repo sea privado."""
import base64
import io
import json
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def paquete() -> str:
    memoria = io.BytesIO()
    with zipfile.ZipFile(memoria, "w", zipfile.ZIP_DEFLATED) as z:
        for r in [RAIZ / "pyproject.toml", RAIZ / "README.md", RAIZ / "herramientas/snapugc.py",
                  RAIZ / "herramientas/snapugc_usados.txt",
                  RAIZ / "herramientas/ronda2.py",
                  *sorted((RAIZ / "src/sismoreel").glob("*.*"))]:
            z.write(r, r.relative_to(RAIZ).as_posix())
    return base64.b64encode(memoria.getvalue()).decode()


def texto(t):
    return {"cell_type": "markdown", "metadata": {}, "source": t}


def codigo(t):
    return {"cell_type": "code", "metadata": {"cellView": "form"}, "execution_count": None, "outputs": [], "source": t}


CELDAS = [
    texto("# sismoreel: ronda 2\n\nConfirma la fórmula 0.2 y prueba CLIP con videos nuevos. "
          "Corre las 3 celdas en orden. No hace falta GPU.\n\n"
          "**Si se corta:** vuelve a correr las celdas 1, 2 y 3. Sigue donde quedó."),
    codigo("#@title 1. Instalar\nimport base64, io, zipfile\n"
           f"zipfile.ZipFile(io.BytesIO(base64.b64decode('{paquete()}'))).extractall('sismoreel')\n"
           "!pip install -q gdown transformers './sismoreel[texto]'\n"
           "!python -c \"import sismoreel, rapidocr_onnxruntime, torch, transformers; "
           "print('INSTALACIÓN LISTA', sismoreel.__version__)\""),
    codigo("#@title 2. Conectar tu Google Drive (ahí se guarda el avance)\n"
           "from google.colab import drive\ndrive.mount('/content/drive')\n"
           "CARPETA = '/content/drive/MyDrive/sismoreel'\n!mkdir -p {CARPETA}\nprint('Avance en', CARPETA)"),
    codigo("#@title 3. Medir todo (déjala corriendo)\nCANTIDAD = 1000 #@param {type:\"integer\"}\n"
           "!python -u sismoreel/herramientas/ronda2.py --cantidad {CANTIDAD} --carpeta {CARPETA}\n"
           "import os\nif os.path.exists(f'{CARPETA}/resultado_ronda2.txt'):\n"
           "    !cd {CARPETA} && zip -qj resultados-ronda2.zip resultado_ronda2.txt medidas_ronda2.csv modelo_clip.npz ronda2.npz\n"
           "    from google.colab import files\n    files.download(f'{CARPETA}/resultados-ronda2.zip')"),
]

if __name__ == "__main__":
    destino = RAIZ / "sismoreel-colab.ipynb"
    destino.write_text(json.dumps({
        "cells": CELDAS, "nbformat": 4, "nbformat_minor": 0,
        "metadata": {"kernelspec": {"name": "python3", "display_name": "Python 3"}, "colab": {"provenance": []}},
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print(destino)
