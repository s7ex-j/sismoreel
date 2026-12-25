"""Comprueba en Colab si SnapUGC sirve para calibrar: qué columnas trae y cuántos enlaces siguen vivos.

    !pip install -q gdown
    !python comprobar_snapugc.py
"""
import csv
import random
import sys
import urllib.request
import zipfile
from pathlib import Path

ARCHIVO = "1Mv5Esq5gGuxRTayabRUb5NmHwEN3JdbD"      # "train set" en dataset/readme.md de SnapUGC_Engagement
MUESTRA = 60


def vivo(url: str) -> bool:
    try:
        pet = urllib.request.Request(url, headers={"Range": "bytes=0-1023", "User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(pet, timeout=15) as r:
            return b"ftyp" in r.read(64)              # cabecera de un MP4 de verdad
    except Exception:
        return False


def main() -> None:
    import gdown

    destino = Path("snapugc_train")
    if not destino.exists() and not gdown.download(id=ARCHIVO, output=str(destino)):
        sys.exit("No se pudo bajar el archivo de Google Drive.")
    if zipfile.is_zipfile(destino):
        with zipfile.ZipFile(destino) as z:
            nombre = next(n for n in z.namelist() if n.endswith(".csv"))
            lineas = z.read(nombre).decode("utf-8", "replace").splitlines()
    else:
        lineas = destino.read_text(encoding="utf-8", errors="replace").splitlines()
    filas = list(csv.DictReader(lineas))
    print(f"{len(filas)} filas. Columnas: {list(filas[0])}")
    print("Primera fila:", {k: str(v)[:60] for k, v in filas[0].items()})
    enlace = next((k for k in filas[0] if "link" in k.lower() or "url" in k.lower()), None)
    if not enlace:
        sys.exit("No hay una columna de enlaces.")
    muestra = random.Random(0).sample(filas, min(MUESTRA, len(filas)))
    ok = sum(vivo(f[enlace]) for f in muestra)
    print(f"Enlaces vivos: {ok} de {len(muestra)} ({100 * ok / len(muestra):.0f} %)")


if __name__ == "__main__":
    main()
