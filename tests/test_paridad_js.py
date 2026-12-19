"""La versión del navegador (docs/verifica.js) da exactamente lo mismo que Python."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from verifica_citas.extraer import RANGO_MAXIMO, extraer, patrones
from verifica_citas.verificar import Datos, verificar

RAIZ = Path(__file__).resolve().parents[1]


def test_patrones_publicados_al_dia():
    publicados = json.loads((RAIZ / "docs" / "data" / "patrones.json").read_text("utf-8"))
    assert publicados == json.loads(json.dumps(patrones(), ensure_ascii=False)), (
        "docs/data/patrones.json no coincide con extraer.py: "
        "corre `uv run verifica-citas datos construir --leyes-mx ../leyes-mx --destino docs/data`"
    )


def test_nombres_publicados_al_dia():
    from importlib import resources

    fuente = json.loads(resources.files("verifica_citas").joinpath("datos/leyes.json").read_text())
    publicados = json.loads((RAIZ / "docs" / "data" / "nombres.json").read_text("utf-8"))
    assert publicados == fuente


@pytest.mark.skipif(shutil.which("node") is None, reason="se necesita Node.js")
def test_mismo_resultado_que_python(tmp_path):
    salida = tmp_path / "js.json"
    subprocess.run(
        ["node", str(RAIZ / "tests" / "js" / "evaluar.mjs"), "--escribir", str(salida)], check=True
    )
    js = json.loads(salida.read_text("utf-8"))
    datos = Datos(RAIZ / "docs" / "data")
    casos = json.loads((RAIZ / "evaluacion" / "casos.json").read_text("utf-8"))["casos"]
    casos += json.loads((RAIZ / "tests" / "fixtures" / "estatales.json").read_text("utf-8"))
    for caso in casos:
        py = []
        for c in extraer(caso["texto"], ley_por_omision=caso.get("ley_por_omision")):
            r = verificar(c, datos, caso.get("fecha"))
            py.append(
                {
                    "ley": c.ley.slug,
                    "articulo": c.articulo,
                    "fraccion": c.fraccion,
                    "estado": r.estado,
                    "inicio": c.inicio,
                    "fin": c.fin,
                    "motivo": r.motivo,
                    "avisos": r.avisos,
                    "enlace": r.enlace,
                }
            )
        assert js[caso["id"]] == py, caso["id"]


def test_mismo_tope_de_rango_que_python():
    js = (RAIZ / "docs" / "verifica.js").read_text("utf-8")
    assert f"b.numero - a.numero <= {RANGO_MAXIMO})" in js
