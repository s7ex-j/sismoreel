"""Convierte las medidas en una curva de atención estimada.

Los pesos salen de cruzar 200 videos de SnapUGC con su retención (docs/RESULTADOS.md) y
falta confirmarlos con videos nuevos. Las escalas son fijas (no se ajustan a cada video)
para que dos versiones se puedan comparar.
"""
from __future__ import annotations

import numpy as np

from .senales import FPS, SILENCIO_DB

PESOS = {"estabilidad": 0.30, "texto": 0.30, "audio": 0.15, "contraste": 0.15, "novedad": 0.10}
NOMBRES = {"estabilidad": "Estabilidad", "texto": "Texto", "audio": "Audio",
           "contraste": "Contraste", "novedad": "Novedad"}
# Fórmula de la versión 0.1, elegida a mano. Solo se conserva para medir si la nueva la supera.
PESOS_V1 = {"novedad": 0.24, "movimiento": 0.22, "audio": 0.20, "texto": 0.14, "foco": 0.10, "contraste": 0.10}
GANCHO_S = 3
UMBRAL = 40          # por debajo, el segundo cuenta como flojo
CAIDA = 12           # puntos que baja respecto al segundo anterior
SIN_NOVEDAD_S = 4.0  # segundos sin corte ni rótulo nuevo


def _escala(x, cero, uno):
    return np.clip((np.asarray(x, float) - cero) / (uno - cero), 0, 1)


def _suave(x, ventana):
    k = np.ones(ventana) / ventana
    borde = ventana // 2
    return np.convolve(np.pad(x, (borde, ventana - 1 - borde), mode="edge"), k, mode="valid")


def _desde(eventos: list[int], n: int) -> np.ndarray:
    """Segundos desde el último evento. El arranque del video cuenta como uno."""
    marca = np.zeros(n)
    ultimo, ev = 0, set(eventos)
    for i in range(n):
        if i in ev:
            ultimo = i
        marca[i] = (i - ultimo) / FPS
    return marca


def normalizar(s: dict) -> dict[str, np.ndarray]:
    """Cada señal de 0 a 1. Una señal que no se pudo medir no aparece."""
    n = s["n"]
    textos = s["texto_cambios"] or []
    v = {
        "novedad": np.exp(-_desde(s["cortes"] + textos, n) / 2.5),
        "movimiento": 1 - np.exp(-s["movimiento"] / 7.0),
        "estabilidad": np.exp(-s["movimiento"] / 7.0),
        "foco": _escala(s["foco"], 20, 40),
        "contraste": _escala(s["contraste"], 8, 24),
    }
    if s["texto_area"] is not None:
        # un rótulo que no cambia va perdiendo efecto
        v["texto"] = _escala(s["texto_area"], 0, 4) * (0.5 + 0.5 * np.exp(-_desde(textos, n) / 4))
    if s["audio_db"] is not None:
        nivel = _escala(s["audio_db"], SILENCIO_DB, -12)
        v["audio"] = 0.6 * nivel + 0.4 * _escala(_suave(s["audio_ataques"], FPS), 0, 0.5)
    else:
        v["audio"] = np.zeros(n)          # sin pista de audio es silencio, no un dato faltante
    return {k: _suave(v[k], 7) if k != "novedad" else v[k] for k in {**PESOS, **PESOS_V1} if k in v}


def _por_segundo(x, n) -> np.ndarray:
    return np.array([np.mean(x[i:i + FPS]) for i in range(0, n, FPS) if n - i >= FPS // 2 or i == 0])


def _silencios(db, n) -> list[tuple[float, float]]:
    if db is None:
        return [(0.0, n / FPS)]
    tramos, ini = [], None
    for i, callado in enumerate(list(db < SILENCIO_DB) + [False]):
        if callado and ini is None:
            ini = i
        elif not callado and ini is not None:
            if i - ini >= 5:
                tramos.append((ini / FPS, i / FPS))
            ini = None
    return tramos


def _consejo(señal: str, s: dict, i: int) -> str:
    tramo = slice(i * FPS, (i + 1) * FPS)
    if señal == "novedad":
        return "Mete un corte, un acercamiento o un rótulo nuevo aquí."
    if señal == "estabilidad":
        return (f"La imagen se mueve mucho ({s['movimiento'][tramo].mean():.0f} % de la pantalla por segundo): "
                "fija la cámara o frena la animación para que se entienda de un vistazo.")
    if señal == "audio":
        if s["audio_db"] is None:
            return "El video no tiene pista de audio: agrega voz, música o un efecto."
        db = s["audio_db"][tramo].mean()
        if db < SILENCIO_DB:
            return "Está en silencio: si no es una pausa a propósito, agrega voz, música o un efecto."
        return f"El audio está bajo o plano ({db:.0f} dB): sube el nivel o marca este momento con un golpe de sonido."
    if señal == "texto":
        if s["texto_area"][tramo].mean() < 0.3:
            return "No hay texto fijo: una palabra clave grande ayuda a quien lo ve sin sonido."
        return "El texto es pequeño o lleva rato igual: agrándalo o cámbialo."
    return "La imagen se ve plana: separa más al sujeto del fondo con luz o color."


def evaluar(s: dict, pesos: dict | None = None) -> dict:
    n = s["n"]
    todas = normalizar(s)
    v = {k: todas[k] for k in PESOS if k in todas}
    pesos = {k: (pesos or PESOS)[k] for k in v}
    total = sum(pesos.values())
    pesos = {k: p / total for k, p in pesos.items()}      # reparte el peso de lo no medido
    aporte = {k: 100 * pesos[k] * v[k] for k in v}
    curva = np.sum(list(aporte.values()), axis=0)

    seg_curva = _por_segundo(curva, n)
    seg_aporte = {k: _por_segundo(a, n) for k, a in aporte.items()}
    desde = _desde(s["cortes"] + (s["texto_cambios"] or []), n)
    silencios = _silencios(s["audio_db"], n)

    m = min(GANCHO_S, len(seg_curva))
    w = np.array([2.0, 1.0, 1.0][:m]); w /= w.sum()       # el primer segundo vale doble
    gancho_partes = [{"senal": k, "puntos": float(seg_aporte[k][:m] @ w), "maximo": 100 * pesos[k]} for k in v]

    viejos = {k: p for k, p in PESOS_V1.items() if k in todas}
    curva_v1 = 100 * np.sum([p * todas[k] for k, p in viejos.items()], axis=0) / sum(viejos.values())

    segundos = []
    for i, valor in enumerate(seg_curva):
        razones = []
        if valor < UMBRAL:
            razones.append(f"la curva está en {valor:.1f}, bajo el umbral de {UMBRAL}")
        if i and seg_curva[i - 1] - valor >= CAIDA:
            razones.append(f"cae {seg_curva[i - 1] - valor:.0f} puntos respecto al segundo anterior")
        quieto = desde[min(n - 1, i * FPS + FPS // 2)]
        if quieto >= SIN_NOVEDAD_S and valor < UMBRAL + 10:
            razones.append(f"van {quieto:.0f} s sin un corte ni un rótulo nuevo")
        perdido = sorted(v, key=lambda k: seg_aporte[k][i] - 100 * pesos[k])
        cambios = []
        if razones:
            cambios = [{"senal": k, "gana": float(100 * pesos[k] - seg_aporte[k][i]), "texto": _consejo(k, s, i)}
                       for k in perdido[:2]]
        segundos.append({"s": i, "curva": float(valor), "aporte": {k: float(seg_aporte[k][i]) for k in v},
                         "riesgo": 0 if not razones else (2 if len(razones) > 1 else 1),
                         "razones": razones, "cambios": cambios})
    return {
        "duracion": n / FPS, "fps": FPS, "pesos": pesos,
        "no_medido": [k for k in PESOS if k not in v],
        "curva": curva, "senales": v,
        "gancho": {"puntaje": float(seg_curva[:m] @ w), "partes": gancho_partes,
                   "v1": float(_por_segundo(curva_v1, n)[:m] @ w)},
        "medidas": {k: x for k, x in todas.items() if k != "estabilidad"},
        "promedio": float(curva.mean()),
        "segundos": segundos,
        "cortes": [c / FPS for c in s["cortes"]],
        "textos": [c / FPS for c in s["texto_cambios"] or []],
        "silencios": silencios,
        "foco": {"x": s["foco_x"], "y": s["foco_y"]},
        "ancho": s["ancho"], "alto": s["alto"],
    }


def a_json(o):
    if isinstance(o, dict):
        return {k: a_json(x) for k, x in o.items()}
    if isinstance(o, (list, tuple)):
        return [a_json(x) for x in o]
    if isinstance(o, np.ndarray):
        return np.round(o, 3).tolist()
    if isinstance(o, (float, np.floating)):
        return round(float(o), 3)
    if isinstance(o, np.integer):
        return int(o)
    return o
