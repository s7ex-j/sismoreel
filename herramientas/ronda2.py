"""Ronda 2: confirma la fórmula 0.2 y prueba la capa CLIP con videos nuevos de SnapUGC.

Baja cada video, lo mide, guarda los números y lo borra. Si se corta, retoma donde quedó.
No enseña resultados hasta terminar: mirar a medias invita a parar cuando conviene.
Las reglas están en docs/RESULTADOS.md.

    python ronda2.py --cantidad 1000 --carpeta /content/drive/MyDrive/sismoreel
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import imageio_ffmpeg
import numpy as np

import snapugc
from sismoreel import calibrar, puntaje, senales

SEGUNDOS = 5                 # la ventana que mide el ECR; el gancho usa los 3 primeros
CLIP = "openai/clip-vit-base-patch16"
GUARDAR_CADA = 20
ALFAS = np.geomspace(0.1, 1000, 13)


def reservado(ident: str) -> bool:
    """3 de cada 10 videos se apartan para el examen final. Depende solo del Id."""
    return int(hashlib.sha1(ident.encode()).hexdigest()[:8], 16) % 10 < 3


# ---------- medir ----------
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
            raise senales.ErrorVideo("sin cuadros para CLIP")
        x = np.frombuffer(crudo[:n * 224 * 224 * 3], np.uint8).reshape(n, 224, 224, 3).astype(np.float32) / 255
        x = (x - [0.48145466, 0.4578275, 0.40821073]) / [0.26862954, 0.26130258, 0.27577711]
        t = self.torch.from_numpy(x.transpose(0, 3, 1, 2).astype(np.float32)).to(self.equipo)
        with self.torch.inference_mode():
            e = self.modelo(pixel_values=t).image_embeds.float().cpu().numpy()
        e /= np.linalg.norm(e, axis=1, keepdims=True)
        return np.concatenate([e, np.repeat(e[-1:], SEGUNDOS - n, axis=0)]).astype(np.float16)


def duracion(ruta: Path) -> float:
    texto = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", "-i", str(ruta)],
                           capture_output=True, text=True, errors="replace").stderr
    h = re.search(r"Duration: (\d+):(\d+):([\d.]+)", texto)
    return int(h[1]) * 3600 + int(h[2]) * 60 + float(h[3]) if h else float("nan")


def medir(ruta: Path, clip: Clip) -> tuple[dict, np.ndarray]:
    r = calibrar.resumen(puntaje.evaluar(senales.extraer(str(ruta), hasta=SEGUNDOS)))
    fila = {k: v for k, v in r.items() if "total" not in k and k != "promedio"}
    fila["duracion"] = duracion(ruta)
    return fila, clip.video(ruta)


# ---------- guardar ----------
class Libreta:
    """Números medidos, en un solo archivo que se reemplaza entero para que un corte no lo dañe."""

    def __init__(self, carpeta: Path):
        self.ruta = carpeta / "ronda2.npz"
        self.ids, self.ecr, self.filas, self.huellas, self.campos = [], [], [], [], []
        self.fallidos: set[str] = set()
        if self.ruta.exists():
            with np.load(self.ruta) as z:
                self.ids, self.ecr = z["ids"].tolist(), z["ecr"].tolist()
                self.campos, self.filas = z["campos"].tolist(), list(z["filas"])
                self.huellas, self.fallidos = list(z["huellas"]), set(z["fallidos"].tolist())

    def anotar(self, ident, ecr, fila, huella):
        self.campos = self.campos or list(fila)
        self.ids.append(ident); self.ecr.append(ecr)
        self.filas.append(np.array([fila[c] for c in self.campos])); self.huellas.append(huella)

    def guardar(self):
        if not self.ids and not self.fallidos:
            return
        parcial = self.ruta.with_name("ronda2.parcial.npz")
        np.savez_compressed(parcial, ids=np.array(self.ids, dtype=str), ecr=np.array(self.ecr, float),
                            campos=np.array(self.campos, dtype=str), filas=np.array(self.filas, float),
                            huellas=np.array(self.huellas, np.float16),
                            fallidos=np.array(sorted(self.fallidos), dtype=str))
        os.replace(parcial, self.ruta)


# ---------- evaluar ----------
def ajustar(X, y, alfa):
    mx, my = X.mean(0), y.mean()
    Z = X - mx
    # forma dual cuando hay más columnas que videos
    if Z.shape[1] > len(Z):
        w = Z.T @ np.linalg.solve(Z @ Z.T + alfa * np.eye(len(Z)), y - my)
    else:
        w = np.linalg.solve(Z.T @ Z + alfa * np.eye(Z.shape[1]), Z.T @ (y - my))
    return w, my - mx @ w


def elegir_alfa(X, y):
    partes = np.array_split(np.random.default_rng(0).permutation(len(y)), 5)
    def nota(alfa):
        p = np.zeros(len(y))
        for f in partes:
            t = np.setdiff1d(np.arange(len(y)), f)
            w, b = ajustar(X[t], y[t], alfa)
            p[f] = X[f] @ w + b
        return calibrar.spearman(p, y)
    return max(ALFAS, key=nota)


def intervalo(f, n, veces=2000):
    azar = np.random.default_rng(0)
    return np.nanpercentile([f(azar.integers(0, n, n)) for _ in range(veces)], [2.5, 97.5])


def pares(p, y):
    i, j = np.triu_indices(len(y), 1)
    ok = (y[i] != y[j]) & (p[i] != p[j])
    return float(np.mean((p[i] > p[j])[ok] == (y[i] > y[j])[ok]))


def informe(lib: Libreta, carpeta: Path, pedidos: int) -> None:
    y, F = np.array(lib.ecr), np.array(lib.filas)
    col = {c: F[:, i] for i, c in enumerate(lib.campos)}
    H = np.array(lib.huellas, np.float64)
    X = np.concatenate([H[:, 0], H.mean(1)], axis=1)      # primer cuadro y promedio de los 5 segundos
    examen = np.array([reservado(i) for i in lib.ids])
    lineas = []
    def di(t=""):
        print(t); lineas.append(t)
    def fila(nombre, p, yy):
        lo, hi = intervalo(lambda i: calibrar.spearman(p[i], yy[i]), len(yy))
        di(f"  {nombre:<26} {calibrar.spearman(p, yy):+.2f}  [{lo:+.2f}, {hi:+.2f}]   {100 * pares(p, yy):.0f} % de pares")
        return lo
    def ganancia(nombre, p, q, yy):
        d = calibrar.spearman(p, yy) - calibrar.spearman(q, yy)
        lo, hi = intervalo(lambda i: calibrar.spearman(p[i], yy[i]) - calibrar.spearman(q[i], yy[i]), len(yy))
        di(f"  {nombre:<26} {d:+.2f}  [{lo:+.2f}, {hi:+.2f}]")
        return lo

    di(f"RONDA 2: {len(y)} videos nuevos ({len(lib.fallidos)} no se pudieron bajar o medir)")
    if len(y) < pedidos:
        di(f"OJO: se pidieron {pedidos}. Con menos videos la prueba acordada queda incompleta.")
    v2, v1 = col["gancho"], col["gancho v0.1"]
    di("\nPRUEBA 1. Fórmula 0.2, sin tocarla, en todos los videos nuevos (Spearman con el ECR)")
    lo = fila("gancho 0.2", v2, y); fila("gancho 0.1", v1, y); fila("solo duración", np.nan_to_num(col["duracion"]), y)
    mejor = calibrar.spearman(v2, y) > calibrar.spearman(v1, y)
    di("  -> " + ("CONFIRMADA" if lo > 0 and mejor else "NO CONFIRMADA"))
    di("\n  Cada señal en 0-3 s:")
    for c in lib.campos:
        if c.endswith("0-3 s"):
            fila(c, col[c], y)

    e, a = examen, ~examen
    di(f"\nPRUEBA 2. CLIP: aprende con {a.sum()} videos y se examina con {e.sum()} apartados")
    wc, bc = ajustar(X[a], y[a], elegir_alfa(X[a], y[a]))
    pc = X @ wc + bc
    S = np.column_stack([col[c] for c in lib.campos if c.endswith("0-3 s")])
    S = (S - S[a].mean(0)) / (S[a].std(0) + 1e-9)
    ws, bs = ajustar(S[a], y[a], elegir_alfa(S[a], y[a]))
    ps = S @ ws + bs
    # junta: para no usar dos veces los mismos videos, CLIP se mide fuera de muestra al aprender la mezcla
    fuera = np.zeros(a.sum()); Xa, ya = X[a], y[a]
    for f in np.array_split(np.random.default_rng(1).permutation(len(ya)), 5):
        t = np.setdiff1d(np.arange(len(ya)), f)
        w, b = ajustar(Xa[t], ya[t], elegir_alfa(Xa[t], ya[t]))
        fuera[f] = Xa[f] @ w + b
    esc = fuera.std() + 1e-9
    wj, bj = ajustar(np.column_stack([fuera / esc, S[a]]), ya, 10.0)
    pj = np.column_stack([pc / esc, S]) @ wj + bj
    fila("gancho 0.2", v2[e], y[e]); fila("6 señales reajustadas", ps[e], y[e])
    solo = fila("CLIP", pc[e], y[e]); fila("CLIP + señales", pj[e], y[e])
    di("  Cuánto gana:")
    lo = ganancia("CLIP sobre gancho 0.2", pc[e], v2[e], y[e])
    lo2 = ganancia("sumar señales a CLIP", pj[e], pc[e], y[e])
    di("  -> CLIP " + ("SE AGREGA" if lo > 0 and solo > 0 else "NO SE AGREGA") + "; las señales "
       + ("SUMAN" if lo2 > 0 else "NO SUMAN de forma clara") + " a la predicción de CLIP")

    (carpeta / "resultado_ronda2.txt").write_text("\n".join(lineas), encoding="utf-8")
    np.savez_compressed(carpeta / "modelo_clip.npz", pesos=wc.astype(np.float32), sesgo=np.float32(bc),
                        base=CLIP, entrenamiento=int(a.sum()))
    with open(carpeta / "medidas_ronda2.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["video", "ECR", "examen", "clip", *lib.campos])
        w.writerows([i, r, int(x), round(float(p), 4), *np.round(z, 4)]
                    for i, r, x, p, z in zip(lib.ids, lib.ecr, examen, pc, lib.filas))


def lote(filas, enlace, ident, copia, carpeta_videos):
    """Baja varios videos a la vez mientras se mide el anterior."""
    def uno(f):
        i = Path(f[ident]).name
        r = carpeta_videos / f"{i}.mp4"
        return f, i, r, snapugc.bajar_de([f[enlace], copia.get(i, "")], r) >= 0
    with ThreadPoolExecutor(6) as h:
        for k in range(0, len(filas), 24):
            siguiente = h.map(uno, filas[k:k + 24])
            yield from siguiente


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--cantidad", type=int, default=1000)
    p.add_argument("--carpeta", type=Path, default=Path("ronda2"))
    a = p.parse_args()
    a.carpeta.mkdir(parents=True, exist_ok=True)

    lib = Libreta(a.carpeta)
    if len(lib.ids) < a.cantidad:
        guardado = a.carpeta / "snapugc_train.csv"
        if not snapugc.archivo_local() and guardado.exists():
            shutil.copy(guardado, "snapugc_train.csv")
        filas = snapugc.filas_snapugc()
        if not guardado.exists():
            shutil.copy(snapugc.archivo_local(), guardado)
        ident, ecr = snapugc.columna(filas, "id"), snapugc.columna(filas, "ecr", "continuation")
        enlace = snapugc.columna(filas, "link", "url")
        if not (ident and ecr and enlace):
            sys.exit(f"No reconozco las columnas: {list(filas[0])}. Pégale esta línea a Claude.")
        vistos = set(snapugc.USADOS.read_text().split()) | set(lib.ids) | lib.fallidos
        filas = random.Random(2).sample(filas, len(filas))        # al azar, pero siempre el mismo orden
        filas = [f for f in filas if Path(f[ident]).name not in vistos and f[ecr].strip()]
        if lib.ids:
            print(f"Retomo: ya había {len(lib.ids)} videos medidos.")
        print("Preparando la copia de respaldo y CLIP...", flush=True)
        copia, clip = snapugc.indice_copia(), Clip()
        if senales._lector_texto().motor is None:
            sys.exit("Falta el detector de texto. Repite la celda 1.")
        inicio, antes, seguidos = time.time(), len(lib.ids), 0
        with tempfile.TemporaryDirectory() as tmp:
            for f, i, ruta, bajo in lote(filas, enlace, ident, copia, Path(tmp)):
                try:
                    if not bajo:
                        raise senales.ErrorVideo("no se pudo bajar")
                    lib.anotar(i, float(f[ecr]), *medir(ruta, clip))
                    seguidos = 0
                except Exception as e:                  # un video dañado no debe parar la noche
                    seguidos += 1
                    if seguidos >= 60:
                        lib.guardar()
                        sys.exit(f"60 videos seguidos fallaron (último: {type(e).__name__}: {e}). "
                                 "Puede ser la conexión: espera un rato y repite la celda.")
                    if seguidos < 10:                   # si falla la red, no los descarta para siempre
                        lib.fallidos.add(i)
                finally:
                    ruta.unlink(missing_ok=True)
                hechos = len(lib.ids)
                if hechos and hechos % GUARDAR_CADA == 0 and seguidos == 0:
                    lib.guardar()
                    falta = (time.time() - inicio) / max(1, hechos - antes) * (a.cantidad - hechos) / 60
                    print(f"{hechos} de {a.cantidad} videos. Faltan unos {falta:.0f} min.", flush=True)
                if hechos >= a.cantidad:
                    break
        lib.guardar()
    if len(lib.ids) < 100:
        sys.exit(f"Solo hay {len(lib.ids)} videos: no alcanza para evaluar.")
    informe(lib, a.carpeta, a.cantidad)


if __name__ == "__main__":
    main()
