"""Pruebas contra el índice publicado (docs/data) y el conjunto de prueba."""

import json
import re
import zipfile
from pathlib import Path

import pytest

from verifica_citas.cli import main
from verifica_citas.documentos import leer
from verifica_citas.evaluacion import evaluar
from verifica_citas.verificar import Datos, verificar_texto

RAIZ = Path(__file__).resolve().parents[1]
DATOS = RAIZ / "docs" / "data"


@pytest.fixture(scope="module")
def datos() -> Datos:
    return Datos(DATOS)


def test_casos_reales(datos):
    texto = (
        "Con fundamento en el artículo 123, apartado A, fracción IV, de la Constitución "
        "y en el artículo 15-A de la LFT."
    )
    estados = [r.estado for r in verificar_texto(texto, datos, "2020-06-01")]
    assert estados == ["reformado", "reformado"]
    estados = [r.estado for r in verificar_texto(texto, datos)]
    assert estados == ["vigente", "derogado"]


def test_errata_del_articulo_123_apartado_b(datos):
    [r] = verificar_texto("la fracción XIII del apartado B del artículo 123 constitucional", datos)
    assert r.estado == "vigente"


def test_evaluacion_y_readme(datos):
    reporte = evaluar(RAIZ / "evaluacion" / "casos.json", datos)
    t = reporte["tasas"]
    assert t["deteccion"] >= 90
    assert t["errores_marcados"] == 100
    assert t["falsas_alarmas"] == 0
    # Las cifras del README son las que calcula la evaluación.
    for nombre in ("README.md", "README.es.md"):
        readme = (RAIZ / nombre).read_text("utf-8")
        bloque = re.search(r"<!-- evaluacion:inicio -->(.*?)<!-- evaluacion:fin -->", readme, re.S)
        assert bloque, nombre
        assert f"{t['deteccion']}" in bloque[1], nombre
        assert f"{t['estado_correcto']}" in bloque[1], nombre


def test_docx(tmp_path):
    ruta = tmp_path / "escrito.docx"
    w = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
    doc = f'<w:document {w}><w:body><w:p><w:r><w:t>Con base en el art. 17-A</w:t></w:r><w:r><w:t xml:space="preserve"> del CFF.</w:t></w:r></w:p></w:body></w:document>'
    notas = f"<w:footnotes {w}><w:footnote><w:p><w:r><w:t>Ver artículo 27 constitucional.</w:t></w:r></w:p></w:footnote></w:footnotes>"
    with zipfile.ZipFile(ruta, "w") as z:
        z.writestr("word/document.xml", doc)
        z.writestr("word/footnotes.xml", notas)
    texto = leer(ruta)
    assert "art. 17-A del CFF" in texto and "27 constitucional" in texto


def test_cli_json(tmp_path, capsys):
    ruta = tmp_path / "escrito.md"
    ruta.write_text("Conforme al artículo 15-A de la LFT.", encoding="utf-8")
    assert main(["revisar", str(ruta), "--datos", str(DATOS), "--formato", "json"]) == 0
    salida = json.loads(capsys.readouterr().out)
    assert salida[0]["citas"][0]["estado"] == "derogado"
    assert main(["revisar", str(ruta), "--datos", str(DATOS), "--estricto"]) == 1


def test_ley_homonima_anterior_y_fechas_propias(datos):
    [r] = verificar_texto("artículo 32 de la LISR vigente hasta el 31 de diciembre de 2013", datos)
    assert r.estado == "no_cubierta" and "01-01-2014" in r.motivo
    [r] = verificar_texto("artículo 15-A de la LFT vigente hasta el 22 de abril de 2021", datos)
    assert r.estado == "reformado" and any("22-04-2021" in a for a in r.avisos)


def test_incisos_con_punto_y_guion(datos):
    [r] = verificar_texto("el inciso h) de la fracción I del artículo 33 del CFF", datos)
    assert r.estado == "vigente"
    [r] = verificar_texto(
        "el inciso b de la fracción XXV del artículo 3 de la Ley de Aguas Nacionales", datos
    )
    assert r.estado == "vigente"
