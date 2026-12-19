"""Comentarios de Word: anclaje exacto, documento intacto y paridad con el navegador.

tests/fixtures/escrito.docx se generó con pandoc a partir de tests/fixtures/escrito.md:
tiene citas partidas entre negritas y texto normal, un enlace, una tabla y una nota al pie.
"""

import re
import shutil
import subprocess
import xml.dom.minidom
import zipfile
from pathlib import Path

import pytest

from verifica_citas.cli import main
from verifica_citas.documentos import leer
from verifica_citas.docx import anotar_docx, mapear, notas_de_resultados, partir_runs
from verifica_citas.extraer import extraer
from verifica_citas.tesis import extraer_tesis
from verifica_citas.verificar import Datos, verificar

RAIZ = Path(__file__).resolve().parents[1]
ESCRITO = RAIZ / "tests" / "fixtures" / "escrito.docx"
FECHA = "2026-12-14T00:00:00Z"


@pytest.fixture(scope="module")
def datos():
    return Datos(RAIZ / "docs" / "data")


def _anotar(datos, destino):
    abrev = {ley["slug"]: ley["abreviatura"] for ley in datos.catalogo["leyes"]}
    largo = len(mapear(zipfile.ZipFile(ESCRITO).read("word/document.xml").decode()).texto)
    texto = leer(ESCRITO)
    resultados = [verificar(c, datos, "2020-06-01") for c in extraer(texto)]
    notas, fuera = notas_de_resultados(resultados, abrev, largo, tesis=extraer_tesis(texto))
    return anotar_docx(ESCRITO, destino, notas, fecha=FECHA), fuera


def test_lectura_incluye_notas_al_pie():
    texto = leer(ESCRITO)
    assert "conforme al artículo 15-A de la Ley Federal del Trabajo" in texto
    assert "[Notas al pie]" in texto and "artículo 15-B de la LFT" in texto


def test_partir_runs_conserva_el_texto():
    xml = "<w:p><w:r><w:rPr><w:b/></w:rPr><w:t>Hola &amp; adiós</w:t></w:r></w:p>"
    nuevo = partir_runs(xml, [5, 7])
    assert mapear(nuevo).texto == "Hola & adiós"
    assert nuevo.count("<w:r>") == 3 and nuevo.count("<w:b/>") == 3


def test_comentarios_exactos(datos, tmp_path):
    destino = tmp_path / "anotado.docx"
    info, fuera = _anotar(datos, destino)
    assert info["anotadas"] == 7 and not info["sin_ancla"]
    assert [r.cita.articulo for r in fuera] == ["15-b"]  # en la nota al pie
    z = zipfile.ZipFile(destino)
    for parte in ("word/document.xml", "word/comments.xml", "[Content_Types].xml"):
        xml.dom.minidom.parseString(z.read(parte))  # bien formado
    doc = z.read("word/document.xml").decode()
    original = zipfile.ZipFile(ESCRITO).read("word/document.xml").decode()
    assert mapear(doc).texto == mapear(original).texto
    anclas = [
        "".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", m[1]))
        for m in re.finditer(r"commentRangeStart w:id=\"\d+\"/>(.*?)<w:commentRangeEnd", doc, re.S)
    ]
    # El artículo 27 de la LSS no lleva comentario: hay una versión de esa fecha y estaba vigente.
    assert anclas[1:] == [
        "artículos 14 y 16 constitucionales",
        "artículo 15-A de la Ley Federal del Trabajo",
        "artículo 123, apartado A, fracción IV, de la Constitución",
        "artículo 1011 de la LFT",
        "artículo 50 de la Ley Federal del Trabajo",
        "artículo 5 de esta Ley",
    ]
    comentarios = z.read("word/comments.xml").decode()
    assert "REFORMADO DESPUÉS DE LA FECHA · art. 15-A · LFT" in comentarios
    assert "No constituye opinión legal" in comentarios


def test_cli_anotar(tmp_path, capsys):
    copia = tmp_path / "escrito.docx"
    shutil.copy(ESCRITO, copia)
    main(["revisar", str(copia), "--datos", str(RAIZ / "docs" / "data"), "--anotar"])
    assert (tmp_path / "escrito.verificado.docx").exists()
    assert "Comentarios: " in capsys.readouterr().err


@pytest.mark.skipif(shutil.which("node") is None, reason="se necesita Node.js")
def test_mismo_docx_que_el_navegador(datos, tmp_path):
    _anotar(datos, tmp_path / "py.docx")
    subprocess.run(
        [
            "node",
            str(RAIZ / "tests" / "js" / "anotar.mjs"),
            str(ESCRITO),
            str(tmp_path / "js.docx"),
            FECHA,
            "2020-06-01",
        ],
        check=True,
    )
    a, b = zipfile.ZipFile(tmp_path / "py.docx"), zipfile.ZipFile(tmp_path / "js.docx")
    assert sorted(a.namelist()) == sorted(b.namelist())
    for nombre in a.namelist():
        assert a.read(nombre) == b.read(nombre), nombre


def test_el_boton_de_descarga_se_puede_ocultar():
    """Con texto pegado no hay .docx que devolver: la caja lleva ``hidden`` y debe respetarse."""
    estilo = (RAIZ / "docs" / "estilo.css").read_text("utf-8")
    assert "[hidden] { display: none !important; }" in estilo
