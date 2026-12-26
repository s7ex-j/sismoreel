import json
import re
import subprocess

import imageio_ffmpeg
import numpy as np
import pytest

from sismoreel import calibrar, cli, puntaje, senales


def ffmpeg(*args):
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-v", "error", *map(str, args)], check=True)


@pytest.fixture(scope="module")
def video(tmp_path_factory):
    """3 s de imagen quieta y muda; luego un corte a 3 s de imagen en movimiento con tono."""
    ruta = tmp_path_factory.mktemp("v") / "a <b>.mp4"
    ffmpeg("-f", "lavfi", "-i", "color=c=0x303030:s=270x480:r=30:d=3",
           "-f", "lavfi", "-i", "testsrc2=s=270x480:r=30:d=3",
           "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono:d=3",
           "-f", "lavfi", "-i", "sine=f=440:r=44100:d=3,volume=4",
           "-filter_complex", "[0][2][1][3]concat=n=2:v=1:a=1[v][a]", "-map", "[v]", "-map", "[a]",
           "-pix_fmt", "yuv420p", ruta)
    return ruta


@pytest.fixture(scope="module")
def medido(video):
    s = senales.extraer(str(video), con_texto=False)
    return s, puntaje.evaluar(s)


def test_encuentra_el_corte_y_nada_mas(medido):
    assert [c / senales.FPS for c in medido[0]["cortes"]] == [pytest.approx(3.0, abs=0.1)]


def test_detecta_el_silencio(medido):
    ini, fin = medido[1]["silencios"][0]
    assert ini == 0 and fin == pytest.approx(3.0, abs=0.2)


def test_camara_agitada_es_riesgo_y_lo_dice():
    n = 60
    mitad = np.arange(n) >= 30
    s = {"n": n, "ancho": 270, "alto": 480, "movimiento": np.where(mitad, 40.0, 1.0),
         "contraste": np.full(n, 16.0), "foco": np.full(n, 30.0), "foco_x": np.zeros(n), "foco_y": np.zeros(n),
         "cortes": [], "texto_area": np.full(n, 2.0), "texto_cambios": [0],
         "audio_db": np.full(n, -28.0), "audio_ataques": np.full(n, 0.2)}
    seg = puntaje.evaluar(s)["segundos"]
    assert not seg[1]["riesgo"] and seg[4]["riesgo"]
    assert seg[4]["cambios"][0]["senal"] == "estabilidad"


def test_los_aportes_suman_el_puntaje(medido):
    r = medido[1]
    assert sum(p["puntos"] for p in r["gancho"]["partes"]) == pytest.approx(r["gancho"]["puntaje"])
    for s in r["segundos"]:
        assert sum(s["aporte"].values()) == pytest.approx(s["curva"])


def test_senal_sin_medir_no_cuenta_como_cero(medido):
    r = medido[1]
    assert r["no_medido"] == ["texto"]
    assert sum(r["pesos"].values()) == pytest.approx(1)


def test_sin_pista_de_audio(video, tmp_path):
    mudo = tmp_path / "mudo.mp4"
    ffmpeg("-i", video, "-an", "-c:v", "copy", mudo)
    r = puntaje.evaluar(senales.extraer(str(mudo), con_texto=False))
    assert r["silencios"] == [(0.0, r["duracion"])]
    assert r["senales"]["audio"].max() == 0


def test_reporte_completo(video, tmp_path):
    salida = tmp_path / "r.html"
    assert cli.main(["analizar", str(video), "--sin-texto", "--sin-contenido", "-o", str(salida)]) == 0
    pagina = salida.read_text(encoding="utf-8")
    datos = json.loads(re.search(r'type="application/json">(.*?)</script>', pagina, re.S)[1])
    assert datos["videos"][0]["nombre"] == "a <b>.mp4"
    assert "<title>a &lt;b&gt;.mp4</title>" in pagina


def test_archivo_inexistente(capsys):
    assert cli.main(["analizar", "no-existe.mp4"]) == 1
    assert "No existe" in capsys.readouterr().err


def test_texto_fijo_ignora_lo_que_se_mueve():
    fijo, movil = [], []
    for k in range(6):
        a, b = np.zeros((90, 50), bool), np.zeros((90, 50), bool)
        a[10:16, 5:45] = True
        b[10 + 8 * k:16 + 8 * k, 5:45] = True
        fijo.append(a); movil.append(b)
    assert senales._texto_fijo(fijo, 30)[1] == [0]
    area, cambios = senales._texto_fijo(movil, 30)
    assert cambios == [] and area.max() == 0


def test_calibrar_distingue_senal_de_ruido():
    azar = np.random.default_rng(1)
    y = azar.random(80)
    filas = [{"buena": v + azar.normal(0, 0.1), "ruido": azar.random()} for v in y]
    tabla = calibrar.comparar(filas, list(y), 500)
    assert tabla[0]["senal"] == "buena" and tabla[0]["lo"] > 0.7
    assert tabla[1]["lo"] < 0 < tabla[1]["hi"]


def test_calibrar_retoma_y_confirma_en_dos_mitades(tmp_path, capsys):
    """Con todo ya medido no abre los videos, y solo la señal real se repite."""
    azar = np.random.default_rng(3)
    y = azar.random(120)
    medidas = {f"{i}.mp4": {"buena": float(v + azar.normal(0, 0.1)), "ruido": float(azar.random())}
               for i, v in enumerate(y)}
    calibrar.guardar_medidas(tmp_path / "m.csv", medidas)
    (tmp_path / "d.csv").write_text("video,ECR\n" + "".join(f"{i}.mp4,{v}\n" for i, v in enumerate(y)))
    assert cli.main(["calibrar", str(tmp_path / "d.csv"), "--metrica", "ECR",
                     "--medidas", str(tmp_path / "m.csv")]) == 0
    lineas = capsys.readouterr().out.splitlines()
    assert "SE REPITE" in next(x for x in lineas if x.strip().startswith("buena"))
    assert "SE REPITE" not in next(x for x in lineas if x.strip().startswith("ruido"))


def test_nota_de_contenido_es_un_puesto():
    from sismoreel import contenido
    m = contenido._modelo()
    d = m["pesos"][:512] + m["pesos"][512:]
    d = d / np.linalg.norm(d)
    bueno, malo = (contenido.puesto(np.repeat(s * d[None], 5, axis=0)) for s in (1, -1))
    assert malo == 0 and bueno == 100
    assert len(m["referencia"]) == 291 and np.all(np.diff(m["referencia"]) >= 0)
