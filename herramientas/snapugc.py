"""Baja una muestra de SnapUGC para calibrar. Pensado para Colab.

    python snapugc.py comprobar            # columnas y cuántos enlaces siguen vivos
    python snapugc.py bajar --cantidad 200 # videos + muestra/muestra.csv
"""
from __future__ import annotations

import argparse
import csv
import io
import random
import sys
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ARCHIVO = "1Mv5Esq5gGuxRTayabRUb5NmHwEN3JdbD"      # "train set" en dataset/readme.md de SnapUGC_Engagement
ORIGEN = Path("snapugc_train")
MUESTRA = Path("muestra")
MAX_MB = 60


def filas_snapugc() -> list[dict[str, str]]:
    if not ORIGEN.exists():
        import gdown
        try:
            listo = gdown.download(id=ARCHIVO, output=str(ORIGEN))
        except Exception as e:
            print(e)
            listo = None
        if not listo:
            sys.exit("\nGoogle Drive no dejó bajar el archivo. Ábrelo a mano en\n"
                     f"https://drive.google.com/file/d/{ARCHIVO}/view\n"
                     "descárgalo, súbelo a Colab con el nombre snapugc_train y repite esta celda.")
    if zipfile.is_zipfile(ORIGEN):
        with zipfile.ZipFile(ORIGEN) as z:
            nombre = next((n for n in z.namelist() if n.lower().endswith(".csv")), None)
            if not nombre:
                sys.exit(f"El ZIP no trae un CSV. Contiene: {z.namelist()[:10]}")
            texto = z.read(nombre).decode("utf-8-sig", "replace")
    else:
        texto = ORIGEN.read_text(encoding="utf-8-sig", errors="replace")
    filas = list(csv.DictReader(io.StringIO(texto, newline="")))
    if not filas:
        sys.exit("El archivo está vacío o no es un CSV.")
    return filas


def columna(filas, *pistas) -> str | None:
    return next((k for k in filas[0] if k and any(p in k.lower() for p in pistas)), None)


def _pedir(url: str, rango: str | None = None):
    cab = {"User-Agent": "Mozilla/5.0"}
    if rango:
        cab["Range"] = rango
    return urllib.request.urlopen(urllib.request.Request(url, headers=cab), timeout=25)


def vivo(url: str) -> bool:
    try:
        with _pedir(url, "bytes=0-1023") as r:
            return b"ftyp" in r.read(64)              # cabecera de un MP4 de verdad
    except Exception:
        return False


def bajar(url: str, destino: Path) -> bool:
    if destino.exists():
        return True
    try:
        with _pedir(url) as r:
            datos = r.read(MAX_MB * 1024 ** 2 + 1)
        if b"ftyp" not in datos[:64] or len(datos) > MAX_MB * 1024 ** 2:
            return False
        parcial = destino.with_suffix(".parcial")
        parcial.write_bytes(datos)
        parcial.replace(destino)
        return True
    except Exception:
        return False


def comprobar(filas, enlace) -> None:
    print(f"{len(filas)} filas. Columnas: {list(filas[0])}")
    print("Primera fila:", {k: str(v)[:60] for k, v in filas[0].items()})
    print("Columna con la retención:", columna(filas, "ecr", "continuation") or "NO ENCONTRADA")
    prueba = random.Random(0).sample(filas, min(60, len(filas)))
    with ThreadPoolExecutor(8) as h:
        ok = sum(h.map(lambda f: vivo(f[enlace]), prueba))
    print(f"ENLACES VIVOS: {ok} de {len(prueba)} ({100 * ok / len(prueba):.0f} %)")


def bajar_muestra(filas, enlace, cantidad: int) -> None:
    ecr, nawp = columna(filas, "ecr", "continuation"), columna(filas, "nawp", "percentage")
    ident = columna(filas, "id")
    if not ecr or not ident:
        sys.exit(f"No reconozco las columnas: {list(filas[0])}. Pégale esta línea a Claude.")
    MUESTRA.mkdir(exist_ok=True)
    orden = random.Random(0).sample(filas, len(filas))    # al azar, pero siempre el mismo orden
    logrados, intentos = [], 0
    with ThreadPoolExecutor(8) as h:
        while len(logrados) < cantidad and intentos < min(len(orden), cantidad * 10):
            tanda = orden[intentos:intentos + 16]
            intentos += len(tanda)
            rutas = [MUESTRA / f"{Path(f[ident]).name}.mp4" for f in tanda]
            for f, r, ok in zip(tanda, rutas, h.map(lambda p: bajar(*p), [(f[enlace], r) for f, r in zip(tanda, rutas)])):
                if ok:
                    logrados.append((r.name, f[ecr], f[nawp] if nawp else ""))
            print(f"\r{min(len(logrados), cantidad)} de {cantidad} videos ({intentos} intentos)", end="", flush=True)
            if intentos >= 160 and not logrados:
                break
    print()
    if not logrados:
        sys.exit("Ningún enlace respondió: SnapUGC ya no se puede bajar por esta vía.")
    with open(MUESTRA / "muestra.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["video", "ECR", "NAWP"])
        w.writerows(logrados[:cantidad])
    print(f"Listo: {MUESTRA / 'muestra.csv'} con {min(len(logrados), cantidad)} videos")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("orden", choices=["comprobar", "bajar"])
    p.add_argument("--cantidad", type=int, default=200)
    a = p.parse_args()
    filas = filas_snapugc()
    enlace = columna(filas, "link", "url")
    if not enlace:
        sys.exit(f"No hay una columna de enlaces. Columnas: {list(filas[0])}")
    comprobar(filas, enlace) if a.orden == "comprobar" else bajar_muestra(filas, enlace, a.cantidad)


if __name__ == "__main__":
    main()
