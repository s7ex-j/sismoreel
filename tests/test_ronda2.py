import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "herramientas"))
import ronda2  # noqa: E402

CAMPOS = ["gancho", "gancho v0.1", "duracion"] + [f"{s} 0-3 s" for s in
          ("novedad", "movimiento", "audio", "texto", "foco", "contraste")]


def llenar(carpeta, n, con_senal, semilla=0):
    azar = np.random.default_rng(semilla)
    lib = ronda2.Libreta(carpeta)
    direccion = azar.normal(size=512); direccion /= np.linalg.norm(direccion)
    for i in range(n):
        y = azar.random()
        fila = {c: azar.random() for c in CAMPOS}
        h = azar.normal(size=(5, 512)) / 22
        if con_senal:
            fila["gancho"] = y + azar.normal(0, 0.5)
            h += (y - 0.5) * 3 * direccion
        lib.anotar(f"v{i}", y, fila, (h / np.linalg.norm(h, axis=1, keepdims=True)).astype(np.float16))
    return lib


def test_reconoce_una_senal_real(tmp_path, capsys):
    ronda2.informe(llenar(tmp_path, 500, True), tmp_path, 500)
    s = capsys.readouterr().out
    assert "-> CONFIRMADA" in s and "CLIP SE AGREGA" in s
    assert (tmp_path / "modelo_clip.npz").exists() and (tmp_path / "medidas_ronda2.csv").exists()


@pytest.mark.parametrize("semilla", [1, 2, 3])
def test_no_confirma_ruido(tmp_path, capsys, semilla):
    ronda2.informe(llenar(tmp_path, 400, False, semilla), tmp_path, 400)
    s = capsys.readouterr().out
    assert "NO CONFIRMADA" in s and "CLIP NO SE AGREGA" in s and "NO SUMAN" in s


def test_la_libreta_retoma(tmp_path):
    lib = llenar(tmp_path, 30, True)
    lib.fallidos.add("roto"); lib.guardar()
    otra = ronda2.Libreta(tmp_path)
    assert otra.ids == lib.ids and otra.campos == CAMPOS and otra.fallidos == {"roto"}
    assert np.allclose(otra.filas, lib.filas) and np.array_equal(otra.huellas, lib.huellas)


def test_el_examen_es_fijo_y_cerca_del_30_por_ciento():
    parte = np.mean([ronda2.reservado(f"id{i}") for i in range(5000)])
    assert 0.27 < parte < 0.33
