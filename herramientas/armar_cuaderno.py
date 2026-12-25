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
                  *sorted((RAIZ / "src/sismoreel").glob("*.*"))]:
            z.write(r, r.relative_to(RAIZ).as_posix())
    return base64.b64encode(memoria.getvalue()).decode()


def texto(t):
    return {"cell_type": "markdown", "metadata": {}, "source": t}


def codigo(t):
    return {"cell_type": "code", "metadata": {"cellView": "form"}, "execution_count": None, "outputs": [], "source": t}


CELDAS = [
    texto("# sismoreel: calibrar con SnapUGC\n\nCorre las celdas en orden, de la 1 a la 5. No hace falta GPU."),
    codigo("#@title 1. Instalar\nimport base64, io, zipfile\n"
           f"zipfile.ZipFile(io.BytesIO(base64.b64decode('{paquete()}'))).extractall('sismoreel')\n"
           "!pip install -q gdown './sismoreel[texto]'\n!python -c \"import sismoreel, rapidocr_onnxruntime; print('INSTALACIÓN LISTA')\""),
    codigo("#@title 2. Comprobar los datos\n!python sismoreel/herramientas/snapugc.py comprobar"),
    codigo("#@title 3. Bajar la muestra\nCANTIDAD = 300 #@param {type:\"integer\"}\n"
           "!python sismoreel/herramientas/snapugc.py bajar --cantidad {CANTIDAD}"),
    codigo("#@title 4. Medir y cruzar con la retención real (la más larga)\n"
           "!sismo calibrar muestra/muestra.csv --metrica ECR --medidas medidas.csv | tee resultado.txt"),
    codigo("#@title 5. Descargar los resultados\n!zip -qj resultados-sismoreel.zip resultado.txt medidas.csv muestra/muestra.csv\n"
           "try:\n    from google.colab import files\n    files.download('resultados-sismoreel.zip')\n"
           "except ImportError:\n    print('resultados-sismoreel.zip')"),
]

if __name__ == "__main__":
    destino = RAIZ / "sismoreel-colab.ipynb"
    destino.write_text(json.dumps({
        "cells": CELDAS, "nbformat": 4, "nbformat_minor": 0,
        "metadata": {"kernelspec": {"name": "python3", "display_name": "Python 3"}, "colab": {"provenance": []}},
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print(destino)
