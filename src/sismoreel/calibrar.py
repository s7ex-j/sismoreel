"""Comprueba qué señales acompañan a una métrica real (retención, ECR, guardados)."""
from __future__ import annotations

import csv
from pathlib import Path

import numpy as np

MINIMO = 30


def _rangos(x: np.ndarray) -> np.ndarray:
    _, inv, veces = np.unique(x, return_inverse=True, return_counts=True)
    return (np.cumsum(veces) - (veces - 1) / 2)[inv]


def spearman(x, y) -> float:
    a, b = _rangos(np.asarray(x, float)), _rangos(np.asarray(y, float))
    if a.std() == 0 or b.std() == 0:
        return float("nan")
    return float(np.corrcoef(a, b)[0, 1])


def leer(ruta: Path, metrica: str) -> list[tuple[Path, float]]:
    with open(ruta, encoding="utf-8-sig", newline="") as f:
        filas = list(csv.DictReader(f))
    if not filas or "video" not in filas[0] or metrica not in filas[0]:
        raise ValueError(f"El CSV necesita las columnas 'video' y '{metrica}'.")
    return [(ruta.parent / x["video"], float(x[metrica])) for x in filas if x[metrica].strip()]


def resumen(r: dict) -> dict[str, float]:
    m = min(3, len(r["segundos"])) * r["fps"]
    datos = {"gancho": r["gancho"]["puntaje"], "gancho v0.1": r["gancho"]["v1"], "promedio": r["promedio"], "duracion": r["duracion"]}
    for k, v in r["medidas"].items():
        datos[f"{k} 0-3 s"] = float(v[:m].mean())
        datos[f"{k} total"] = float(v.mean())
    return datos


def comparar(filas: list[dict[str, float]], metrica: list[float], repeticiones: int = 2000) -> list[dict]:
    """Spearman con intervalo del 95 % por remuestreo, de mayor a menor efecto."""
    y, azar, salida = np.array(metrica, float), np.random.default_rng(0), []
    for k in filas[0]:
        if not all(k in f for f in filas):
            continue
        x = np.array([f[k] for f in filas])
        muestras = [spearman(x[i], y[i]) for i in azar.integers(0, len(y), (repeticiones, len(y)))]
        lo, hi = np.nanpercentile(muestras, [2.5, 97.5]) if not np.all(np.isnan(muestras)) else (np.nan, np.nan)
        salida.append({"senal": k, "rho": spearman(x, y), "lo": float(lo), "hi": float(hi)})
    return sorted(salida, key=lambda f: -abs(np.nan_to_num(f["rho"])))


def mitades(videos: list[str]) -> tuple[list[int], list[int]]:
    """Parte los videos en dos grupos al azar, siempre igual para los mismos videos."""
    orden = np.random.default_rng(0).permutation(np.argsort(videos))
    return sorted(orden[::2].tolist()), sorted(orden[1::2].tolist())


def se_repite(a: dict, b: dict) -> bool:
    """La señal apunta al mismo lado en las dos mitades y ninguna incluye el cero."""
    return (a["lo"] > 0 and b["lo"] > 0) or (a["hi"] < 0 and b["hi"] < 0)


def cargar_medidas(ruta: Path | None) -> dict[str, dict[str, float]]:
    if not ruta or not ruta.exists():
        return {}
    with open(ruta, encoding="utf-8", newline="") as f:
        return {x.pop("video"): {k: float(v) for k, v in x.items()} for x in csv.DictReader(f)}


def guardar_medidas(ruta: Path, medidas: dict[str, dict[str, float]]) -> None:
    campos = ["video", *next(iter(medidas.values()))]
    parcial = ruta.with_suffix(".parcial")
    with open(parcial, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, campos)
        w.writeheader()
        w.writerows({"video": v, **m} for v, m in medidas.items())
    parcial.replace(ruta)
