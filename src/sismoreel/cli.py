from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import calibrar, contenido, puntaje, reporte, senales


def _medir(video: Path, args) -> dict:
    if not video.is_file():
        raise senales.ErrorVideo(f"No existe el archivo: {video}")
    print(f"Midiendo {video.name}...", file=sys.stderr)
    pesos = None
    if args.pesos:
        pesos = json.loads(args.pesos.read_text(encoding="utf-8"))
        if set(pesos) != set(puntaje.PESOS) or min(pesos.values()) < 0 or sum(pesos.values()) <= 0:
            raise ValueError("El archivo de pesos debe tener exactamente: " + ", ".join(puntaje.PESOS))
    r = puntaje.evaluar(senales.extraer(str(video), not args.sin_texto), pesos)
    r["contenido"] = None
    if args.orden != "calibrar" and not args.sin_contenido and contenido.disponible():
        try:
            r["contenido"] = contenido.evaluar(video)
        except OSError as e:                 # primera vez sin internet: falta bajar CLIP
            print(f"  Sin nota de contenido: no pude cargar CLIP ({str(e).splitlines()[0]})", file=sys.stderr)
    return r


def _resumen(video: Path, r: dict) -> None:
    print(f"\n{video.name}: gancho {r['gancho']['puntaje']:.0f}/100, promedio {r['promedio']:.0f}/100")
    if r["contenido"] is not None:
        print(f"  Contenido: supera a {r['contenido']:.0f} de cada 100 videos de referencia (solo imagen, primeros 5 s)")
    elif not contenido.disponible():
        print("  Contenido sin medir: instala el extra con  pip install sismoreel[contenido]")
    grupos: list[list[dict]] = []
    for s in (x for x in r["segundos"] if x["riesgo"]):
        mismo = grupos and grupos[-1][-1]["s"] == s["s"] - 1 and \
            grupos[-1][-1]["cambios"][0]["senal"] == s["cambios"][0]["senal"]
        if mismo:
            grupos[-1].append(s)
        else:
            grupos.append([s])
    for g in grupos:
        nivel = "RIESGO " if max(s["riesgo"] for s in g) == 2 else "revisar"
        peor = min(g, key=lambda s: s["curva"])
        print(f"  {g[0]['s']:>3}-{g[-1]['s'] + 1} s  {nivel}  {peor['cambios'][0]['texto']}")
    if "texto" in r["no_medido"]:
        print("  Texto sin medir: instala el extra con  pip install sismoreel[texto]")


def main(argv: list[str] | None = None) -> int:
    for flujo in (sys.stdout, sys.stderr):           # consolas de Windows sin UTF-8
        if hasattr(flujo, "reconfigure"):
            flujo.reconfigure(errors="replace")
    p = argparse.ArgumentParser(prog="sismo", description="Mide un reel segundo a segundo.")
    sub = p.add_subparsers(dest="orden", required=True)
    comun = argparse.ArgumentParser(add_help=False)
    comun.add_argument("--sin-texto", action="store_true", help="no buscar texto en pantalla (más rápido)")
    comun.add_argument("--sin-contenido", action="store_true", help="no usar CLIP (más rápido)")
    comun.add_argument("--pesos", type=Path, help="JSON con los pesos de cada señal")

    a = sub.add_parser("analizar", parents=[comun], help="reporte de un video")
    a.add_argument("video", type=Path)
    a.add_argument("-o", "--salida", type=Path, help="HTML de salida (por defecto, junto al video)")
    c = sub.add_parser("comparar", parents=[comun], help="compara 2 o 3 versiones")
    c.add_argument("videos", type=Path, nargs="+")
    c.add_argument("-o", "--salida", type=Path, default=Path("comparacion.sismo.html"))
    k = sub.add_parser("calibrar", parents=[comun], help="cruza las señales con una métrica real")
    k.add_argument("csv", type=Path, help="CSV con la columna 'video' y la métrica")
    k.add_argument("--metrica", required=True)
    k.add_argument("--medidas", type=Path, help="CSV donde guardar lo medido, para retomar si se corta")
    args = p.parse_args(argv)

    try:
        if args.orden == "calibrar":
            return _calibrar(args)
        videos = [args.video] if args.orden == "analizar" else args.videos
        if args.orden == "comparar" and not 2 <= len(videos) <= 3:
            p.error("comparar necesita 2 o 3 videos")
        resultados = [(v, _medir(v, args)) for v in videos]
        salida = args.salida or args.video.with_suffix(".sismo.html")
        reporte.escribir(resultados, salida)
        salida.with_suffix(".json").write_text(
            json.dumps({v.name: puntaje.a_json(r) for v, r in resultados}, ensure_ascii=False), encoding="utf-8")
        for v, r in resultados:
            _resumen(v, r)
        print(f"\nReporte: {salida}")
        return 0
    except (senales.ErrorVideo, ValueError, OSError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1


def _calibrar(args) -> int:
    medidas = calibrar.cargar_medidas(args.medidas)
    nombres, filas, metrica = [], [], []
    lista = calibrar.leer(args.csv, args.metrica)
    for i, (video, valor) in enumerate(lista, 1):
        if video.name not in medidas:
            print(f"[{i}/{len(lista)}] ", end="", file=sys.stderr)
            try:
                medidas[video.name] = calibrar.resumen(_medir(video, args))
            except senales.ErrorVideo as e:
                print(f"  omitido: {e}", file=sys.stderr)
                continue
            if args.medidas:
                calibrar.guardar_medidas(args.medidas, medidas)
        nombres.append(video.name)
        filas.append(medidas[video.name])
        metrica.append(valor)
    n = len(filas)
    if n < 5:
        raise ValueError(f"Solo hay {n} videos medidos; hacen falta al menos 5.")
    tabla = calibrar.comparar(filas, metrica)
    print(f"\n{n} videos, métrica '{args.metrica}'. Correlación de Spearman e intervalo del 95 %:")
    partir = n >= 2 * calibrar.MINIMO
    if partir:
        a, b = ({f["senal"]: f for f in calibrar.comparar([filas[i] for i in g], [metrica[i] for i in g])}
                for g in calibrar.mitades(nombres))
        print(f"  {'':<20} {'todos':<23} mitad A  mitad B")
    for f in tabla:
        linea = f"  {f['senal']:<20} {f['rho']:+.2f}  [{f['lo']:+.2f}, {f['hi']:+.2f}]"
        if partir:
            x, y = a[f["senal"]], b[f["senal"]]
            linea += f"   {x['rho']:+.2f}    {y['rho']:+.2f}" + ("   SE REPITE" if calibrar.se_repite(x, y) else "")
        print(linea)
    if partir:
        print("\nSE REPITE: apunta al mismo lado en las dos mitades por separado. Las demás pueden ser azar.")
    else:
        print(f"\nCon menos de {2 * calibrar.MINIMO} videos no se puede comprobar en dos mitades: "
              "esto es solo un indicio, no cambies los pesos todavía.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
