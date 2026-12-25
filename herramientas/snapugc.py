"""Baja una muestra de SnapUGC para calibrar. Pensado para Colab.

    python snapugc.py comprobar            # columnas y cuántos enlaces siguen vivos
    python snapugc.py bajar --cantidad 200 # videos + muestra/muestra.csv
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import random
import sys
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ARCHIVO = "1Mv5Esq5gGuxRTayabRUb5NmHwEN3JdbD"      # "train set" en dataset/readme.md de SnapUGC_Engagement
ORIGEN = Path("snapugc_train")
MUESTRA = Path("muestra")
USADOS = Path(__file__).with_name("snapugc_usados.txt")
MAX_MB = 60
# Copia no oficial de los videos en Hugging Face, con el mismo Id. Las métricas salen siempre del CSV oficial.
COPIA = [f"tcm03/SnapUGC_{i}" for i in range(4)] + ["tcm03/SnapUGC"]
HF = "https://huggingface.co"


def archivo_local() -> Path | None:
    """El archivo ya bajado o subido a mano, con el nombre que le haya puesto el navegador."""
    hallados = [p for p in Path(".").glob("*") if p.is_file()
                and p.name.lower().startswith(("snapugc_train", "train_data", "train_set"))]
    return max(hallados, key=lambda p: p.stat().st_size, default=None)


def filas_snapugc() -> list[dict[str, str]]:
    origen = archivo_local()
    if not origen:
        import gdown
        try:
            listo = gdown.download(id=ARCHIVO, output=str(ORIGEN))
        except Exception as e:
            print(e)
            listo = None
        if not listo:
            sys.exit("\nGoogle Drive no dejó bajar el archivo. Ábrelo a mano en\n"
                     f"https://drive.google.com/file/d/{ARCHIVO}/view\n"
                     "descárgalo, súbelo a Colab como snapugc_train.csv, espera a que termine de subir "
                     "y repite esta celda.")
        origen = ORIGEN
    print(f"Usando {origen} ({origen.stat().st_size / 1024 ** 2:.1f} MB)")
    if zipfile.is_zipfile(origen):
        with zipfile.ZipFile(origen) as z:
            nombre = next((n for n in z.namelist() if n.lower().endswith(".csv")), None)
            if not nombre:
                sys.exit(f"El ZIP no trae un CSV. Contiene: {z.namelist()[:10]}")
            texto = z.read(nombre).decode("utf-8-sig", "replace")
    else:
        texto = origen.read_text(encoding="utf-8-sig", errors="replace")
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


def bajar_de(urls: list[str], destino: Path) -> int:
    """Prueba cada dirección en orden. Devuelve el número de la que sirvió, o -1."""
    return next((i for i, u in enumerate(urls) if u and bajar(u, destino)), -1)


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


def indice_copia() -> dict[str, str]:
    """Id del video -> dirección en la copia de Hugging Face."""
    indice: dict[str, str] = {}
    for repo in COPIA:
        try:
            with _pedir(f"{HF}/api/datasets/{repo}") as r:
                archivos = json.load(r).get("siblings", [])
        except Exception as e:
            print(f"No pude leer la copia {repo}: {type(e).__name__}")
            continue
        for a in archivos:
            nombre = a["rfilename"]
            if nombre.endswith(".mp4"):
                indice.setdefault(Path(nombre).stem, f"{HF}/datasets/{repo}/resolve/main/{nombre}")
    return indice


def comprobar(filas, enlace) -> None:
    print(f"{len(filas)} filas. Columnas: {list(filas[0])}")
    print("Primera fila:", {k: str(v)[:60] for k, v in filas[0].items()})
    print("Columna con la retención:", columna(filas, "ecr", "continuation") or "NO ENCONTRADA")
    prueba = random.Random(0).sample(filas, min(60, len(filas)))
    with ThreadPoolExecutor(8) as h:
        ok = sum(h.map(lambda f: vivo(f[enlace]), prueba))
    print(f"ENLACES VIVOS: {ok} de {len(prueba)} ({100 * ok / len(prueba):.0f} %)")
    copia, ident = indice_copia(), columna(filas, "id")
    cubre = sum(Path(f[ident]).name in copia for f in filas) if ident else 0
    print(f"EN LA COPIA: {cubre} de {len(filas)} ({100 * cubre / len(filas):.0f} %)")


def bajar_muestra(filas, enlace, cantidad: int) -> None:
    ecr, nawp = columna(filas, "ecr", "continuation"), columna(filas, "nawp", "percentage")
    ident = columna(filas, "id")
    if not ecr or not ident:
        sys.exit(f"No reconozco las columnas: {list(filas[0])}. Pégale esta línea a Claude.")
    MUESTRA.mkdir(exist_ok=True)
    if USADOS.exists():                                    # no repetir los que ya sirvieron para ajustar
        usados = set(USADOS.read_text().split())
        filas = [f for f in filas if Path(f[ident]).name not in usados]
    orden = random.Random(0).sample(filas, len(filas))    # al azar, pero siempre el mismo orden
    copia = indice_copia()
    logrados, intentos, de_copia = [], 0, 0
    with ThreadPoolExecutor(8) as h:
        while len(logrados) < cantidad and intentos < min(len(orden), cantidad * 10):
            tanda = orden[intentos:intentos + 16]
            intentos += len(tanda)
            rutas = [MUESTRA / f"{Path(f[ident]).name}.mp4" for f in tanda]
            urls = [[f[enlace], copia.get(r.stem, "")] for f, r in zip(tanda, rutas)]
            for f, r, cual in zip(tanda, rutas, h.map(lambda p: bajar_de(*p), zip(urls, rutas))):
                if cual >= 0:
                    logrados.append((r.name, f[ecr], f[nawp] if nawp else ""))
                    de_copia += cual == 1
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
    print(f"Conseguidos {len(logrados)} de {intentos} intentos; {de_copia} salieron de la copia.")
    if len(logrados) < 0.8 * intentos:
        print("OJO: faltan muchos videos. Los que siguen en línea pueden no representar al resto.")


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
