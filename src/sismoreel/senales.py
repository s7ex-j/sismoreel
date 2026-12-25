"""Extrae las señales de un video. Todo son medidas físicas, sin opinión."""
from __future__ import annotations

import re
import subprocess
from functools import lru_cache

import cv2
import imageio_ffmpeg
import numpy as np

FPS = 10            # muestras por segundo de todas las señales
ANCHO = 480         # ancho al que se leen los cuadros
CADA_TEXTO = 5      # el texto se busca cada 5 muestras (2 veces por segundo)
SR = 16000
SILENCIO_DB = -45.0


class ErrorVideo(RuntimeError):
    pass


def _info(ruta: str) -> tuple[int, int, bool]:
    """Ancho y alto ya rotados, y si hay audio."""
    cap = cv2.VideoCapture(ruta)
    ok, cuadro = cap.read()
    cap.release()
    if not ok:
        raise ErrorVideo(f"No pude leer el video: {ruta}")
    alto, ancho = cuadro.shape[:2]
    salida = subprocess.run(
        [imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", "-i", ruta],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    ).stderr
    return ancho, alto, bool(re.search(r"Stream #.*Audio:", salida))


def _tope(hasta: float | None) -> list[str]:
    return ["-t", str(hasta)] if hasta else []


def _cuadros(ruta: str, ancho: int, alto: int, hasta: float | None = None):
    proceso = subprocess.Popen(
        [imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-i", ruta, *_tope(hasta),
         "-vf", f"fps={FPS},scale={ancho}:{alto}",
         "-f", "rawvideo", "-pix_fmt", "bgr24", "-"],
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
    )
    tam = ancho * alto * 3
    try:
        while len(datos := proceso.stdout.read(tam)) == tam:
            yield np.frombuffer(datos, np.uint8).reshape(alto, ancho, 3)
    finally:
        proceso.stdout.close()
        proceso.wait()


def _concentracion(gris: np.ndarray) -> tuple[float, float, float]:
    """Saliencia por residuo espectral (Hou y Zhang, 2007).

    Devuelve qué parte de la saliencia cae en el 10 % más llamativo del cuadro
    y el centro de esa zona (0-1).
    """
    chico = cv2.resize(gris, (64, 64), interpolation=cv2.INTER_AREA).astype(np.float32)
    f = np.fft.fft2(chico)
    log = np.log(np.abs(f) + 1e-6).astype(np.float32)
    residuo = log - cv2.blur(log, (3, 3))
    mapa = np.abs(np.fft.ifft2(np.exp(residuo + 1j * np.angle(f)))) ** 2
    mapa = cv2.GaussianBlur(mapa.astype(np.float32), (0, 0), 2.5)
    total = float(mapa.sum()) or 1.0
    fuerte = np.where(mapa >= np.quantile(mapa, 0.9), mapa, 0)
    ys, xs = np.mgrid[0:64, 0:64]
    suma = float(fuerte.sum()) or 1.0
    return suma / total, float((fuerte * xs).sum() / suma / 63), float((fuerte * ys).sum() / suma / 63)


class _Texto:
    """Detector de texto opcional (extra `texto`)."""

    def __init__(self):
        try:
            from rapidocr_onnxruntime import RapidOCR
        except ImportError:
            self.motor = None
        else:
            lector = RapidOCR()
            # el detector cambió de nombre entre versiones (1.2: text_detector, 1.3+: text_det)
            self.motor = getattr(lector, "text_det", None) or lector.text_detector

    def cajas(self, cuadro) -> np.ndarray:
        alto, ancho = cuadro.shape[:2]
        # solo el detector: interesa dónde hay texto, no qué dice
        res, _ = self.motor(cuadro)
        if res is None or len(res) == 0:
            return np.zeros((0, 4))
        p = np.array(res, dtype=float).reshape(len(res), 4, 2)
        esq = np.concatenate([p.min(axis=1), p.max(axis=1)], axis=1)
        return esq / [ancho, alto, ancho, alto]


@lru_cache(maxsize=1)
def _lector_texto() -> _Texto:
    return _Texto()


def _mascara(cajas: np.ndarray) -> np.ndarray:
    m = np.zeros((90, 50), bool)
    for x0, y0, x1, y1 in cajas:
        m[int(y0 * 90):int(np.ceil(y1 * 90)), int(x0 * 50):int(np.ceil(x1 * 50))] = True
    return m


def _texto_fijo(mascaras: list[np.ndarray], n: int) -> tuple[np.ndarray, list[int]]:
    """Se queda con el texto quieto en pantalla (rótulos y subtítulos).

    Un cartel o un envase que se mueve con la cámara no coincide consigo mismo
    medio segundo después, así que no cuenta.
    """
    area, cambios = np.zeros(n), []
    vigente = np.zeros_like(mascaras[0])
    for k, m in enumerate(mascaras):
        quieto = np.zeros_like(m)
        for vecino in mascaras[max(0, k - 1):k] + mascaras[k + 1:k + 2]:
            quieto |= m & vecino
        if len(mascaras) == 1:
            quieto = m
        area[k * CADA_TEXTO:(k + 1) * CADA_TEXTO] = quieto.mean() * 100
        nuevo = (quieto & ~vigente).sum()
        if quieto.sum() >= 25 and nuevo > 0.5 * quieto.sum():
            cambios.append(k * CADA_TEXTO)
        if quieto.sum() >= 25 or m.sum() < 12:
            vigente = quieto
    return area, cambios


def _cortes(dif_hist: np.ndarray, dif_pix: np.ndarray) -> list[int]:
    """Un corte es un salto de color y de imagen que destaca sobre sus vecinos."""
    cortes: list[int] = []
    ultimo = -9
    for i in range(1, len(dif_pix)):
        cerca = np.r_[dif_pix[max(1, i - 4):i], dif_pix[i + 1:i + 5]]
        base = float(np.median(cerca)) if len(cerca) else 0.0
        salto = dif_pix[i] > 0.09 and dif_pix[i] > 2.2 * base
        # dos tomas del mismo lugar comparten colores: ahí se exige un salto más marcado
        if salto and (dif_hist[i] > 0.22 or dif_pix[i] > 3.0 * base):
            if i - ultimo >= 3:
                cortes.append(i)
            ultimo = i
    return cortes


def _audio(ruta: str, n: int, hasta: float | None = None) -> tuple[np.ndarray, np.ndarray]:
    """Nivel en dBFS y ataques (subida brusca de energía por bandas)."""
    crudo = subprocess.run(
        [imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-i", ruta, *_tope(hasta), "-vn",
         "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
        capture_output=True,
    ).stdout
    x = np.frombuffer(crudo[: len(crudo) // 4 * 4], np.float32)
    paso = SR // FPS
    x = np.pad(x, (0, max(0, n * paso - len(x))))[: n * paso].reshape(n, paso)
    db = 20 * np.log10(np.sqrt((x ** 2).mean(axis=1)) + 1e-6)
    espectro = np.abs(np.fft.rfft(x * np.hanning(paso), axis=1))
    bandas = np.stack([b.sum(axis=1) for b in np.array_split(espectro[:, 1:], 24, axis=1)], axis=1)
    bandas = np.log1p(bandas)
    flujo = np.r_[0.0, np.maximum(np.diff(bandas, axis=0), 0).mean(axis=1)]
    return db, flujo


def extraer(ruta: str, con_texto: bool = True, hasta: float | None = None) -> dict:
    """Mide todo el video, o solo los primeros `hasta` segundos."""
    ancho0, alto0, hay_audio = _info(ruta)
    ancho = min(ANCHO, ancho0) // 2 * 2
    alto = round(alto0 * ancho / ancho0 / 2) * 2
    ocr = _lector_texto() if con_texto else None
    hay_texto = bool(ocr and ocr.motor)

    mov, contraste, foco, foco_x, foco_y = [], [], [], [], []
    d_hist, d_pix, mascaras = [], [], []
    gris_prev = hist_prev = None

    for i, cuadro in enumerate(_cuadros(ruta, ancho, alto, hasta)):
        chico = cv2.resize(cuadro, (128, max(16, round(128 * alto / ancho))), interpolation=cv2.INTER_AREA)
        gris = cv2.cvtColor(chico, cv2.COLOR_BGR2GRAY)
        hist = cv2.calcHist([cv2.cvtColor(chico, cv2.COLOR_BGR2HSV)], [0, 1, 2], None,
                            [12, 6, 6], [0, 180, 0, 256, 0, 256])
        hist = cv2.normalize(hist, None, 1, 0, cv2.NORM_L1)
        if gris_prev is None:
            mov.append(0.0); d_hist.append(0.0); d_pix.append(0.0)
        else:
            flujo = cv2.calcOpticalFlowFarneback(gris_prev, gris, None, 0.5, 3, 15, 2, 5, 1.1, 0)
            # % de la altura de la pantalla que se desplaza la imagen por segundo
            mov.append(float(np.hypot(flujo[..., 0], flujo[..., 1]).mean()) / gris.shape[0] * FPS * 100)
            d_hist.append(float(cv2.compareHist(hist_prev, hist, cv2.HISTCMP_BHATTACHARYYA)))
            d_pix.append(float(cv2.absdiff(gris, gris_prev).mean()) / 255)
        contraste.append(float(gris.std()) / 255 * 100)
        c, x, y = _concentracion(gris)
        foco.append(c * 100); foco_x.append(x); foco_y.append(y)
        if hay_texto and i % CADA_TEXTO == 0:
            mascaras.append(_mascara(ocr.cajas(cuadro)))
        gris_prev, hist_prev = gris, hist

    n = len(mov)
    if n < FPS:
        raise ErrorVideo("El video dura menos de 1 segundo.")
    cortes = _cortes(np.array(d_hist), np.array(d_pix))
    mov = np.array(mov)
    for c in cortes:                       # el salto de un corte no es movimiento
        mov[c] = mov[c - 1]
    if n > 1:
        mov[0] = mov[1]
    area, cambios = _texto_fijo(mascaras, n) if hay_texto else (None, None)
    db, flujo = _audio(ruta, n, hasta) if hay_audio else (None, None)
    return {
        "n": n, "ancho": ancho0, "alto": alto0,
        "movimiento": mov, "contraste": np.array(contraste), "foco": np.array(foco),
        "foco_x": np.array(foco_x), "foco_y": np.array(foco_y), "cortes": cortes,
        "texto_area": area,
        "texto_cambios": cambios,
        "audio_db": db, "audio_ataques": flujo,
    }
