"""Citas de tesis del SJF: detección, revisión de formato, paridad con el navegador y Word."""

import json
import shutil
import subprocess
import zipfile
from pathlib import Path

import pytest

from verifica_citas.cli import main
from verifica_citas.documentos import leer
from verifica_citas.docx import anotar_docx, mapear, notas_de_resultados
from verifica_citas.extraer import extraer
from verifica_citas.tesis import extraer_tesis
from verifica_citas.verificar import Datos, verificar

RAIZ = Path(__file__).resolve().parents[1]
CASOS = json.loads((RAIZ / "evaluacion" / "tesis.json").read_text("utf-8"))["casos"]
DOCX = RAIZ / "tests" / "fixtures" / "tesis.docx"
FECHA = "2026-12-17T00:00:00Z"


@pytest.mark.parametrize("caso", CASOS, ids=[c["id"] for c in CASOS])
def test_casos(caso):
    obtenido = [
        {
            "clave": t.clave,
            "registro": t.registro,
            "estado": t.estado,
            "tipo": t.tipo,
            "avisos": len(t.avisos),
        }
        for t in extraer_tesis(caso["texto"])
    ]
    assert obtenido == caso["esperado"]


def test_enlace_y_posiciones():
    texto = "Véase la jurisprudencia 2a./J. 58/2010, registro digital 164618."
    (t,) = extraer_tesis(texto)
    assert t.url == "https://sjf2.scjn.gob.mx/detalle/tesis/164618"
    assert texto[t.inicio : t.fin] == "2a./J. 58/2010"
    assert texto[t.inicio_registro : t.fin_registro].endswith("164618")
    assert t.organo == "Segunda Sala de la SCJN"
    assert t.anio == 2010


def test_no_cambia_las_citas_a_articulos():
    texto = "Con fundamento en el artículo 17-A del CFF y la jurisprudencia 2a./J. 58/2010."
    assert [(c.ley.slug, c.articulo) for c in extraer(texto)] == [("cff", "17-a")]


@pytest.mark.skipif(shutil.which("node") is None, reason="se necesita Node.js")
def test_mismo_resultado_que_el_navegador(tmp_path):
    salida = tmp_path / "js.json"
    subprocess.run(["node", str(RAIZ / "tests" / "js" / "tesis.mjs"), str(salida)], check=True)
    js = json.loads(salida.read_text("utf-8"))
    for caso in CASOS:
        py = [
            {
                "clave": t.clave,
                "organo": t.organo,
                "tipo": t.tipo,
                "epoca": t.epoca,
                "anio": t.anio,
                "registro": t.registro,
                "estado": t.estado,
                "motivo": t.motivo,
                "avisos": t.avisos,
                "url": t.url,
                "inicio": t.inicio,
                "fin": t.fin,
            }
            for t in extraer_tesis(caso["texto"])
        ]
        assert js[caso["id"]] == py, caso["id"]


def _anotar_py(destino):
    datos = Datos(RAIZ / "docs" / "data")
    abrev = {ley["slug"]: ley["abreviatura"] for ley in datos.catalogo["leyes"]}
    texto = leer(DOCX)
    largo = len(mapear(zipfile.ZipFile(DOCX).read("word/document.xml").decode()).texto)
    resultados = [verificar(c, datos, "2020-06-01") for c in extraer(texto)]
    notas, _ = notas_de_resultados(resultados, abrev, largo, tesis=extraer_tesis(texto))
    return notas, anotar_docx(DOCX, destino, notas, fecha=FECHA)


def test_comentarios_de_tesis_en_word(tmp_path):
    notas, info = _anotar_py(tmp_path / "py.docx")
    resumen = notas[0].parrafos
    assert any(p.startswith("Tesis del SJF: 4;") for p in resumen)
    assert any("Tesis en notas al pie" in p and "I.4o.C.3 K (11a.)" in p for p in resumen)
    textos = [" ".join(n.parrafos) for n in notas[1:]]
    assert any(
        "SIN REGISTRO DIGITAL · 1a. CCLXXIV/2016 (10a.)" in t and "Aviso:" in t for t in textos
    )
    assert any("REGISTRO NO VÁLIDO · XXI.1o.P.A. J/12 · registro 12345678" in t for t in textos)
    # La tesis con registro y sin avisos no se comenta (sin --anotar-todas).
    assert not any("164618" in t for t in textos)
    assert info["sin_ancla"] == []
    comentarios = zipfile.ZipFile(tmp_path / "py.docx").read("word/comments.xml").decode()
    assert "XXI.1o.P.A. J/12" in comentarios


@pytest.mark.skipif(shutil.which("node") is None, reason="se necesita Node.js")
def test_mismo_docx_que_el_navegador(tmp_path):
    _anotar_py(tmp_path / "py.docx")
    subprocess.run(
        [
            "node",
            str(RAIZ / "tests" / "js" / "anotar.mjs"),
            str(DOCX),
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


def test_cli_json_y_estricto(tmp_path, capsys):
    archivo = tmp_path / "escrito.md"
    archivo.write_text(
        "Véase la jurisprudencia 2a./J. 58/2010, registro digital 164618, y la tesis "
        "I.4o.C.3 K (11a.), registro digital 12345678.",
        encoding="utf-8",
    )
    datos = str(RAIZ / "docs" / "data")
    codigo = main(["revisar", str(archivo), "--datos", datos, "--formato", "json", "--estricto"])
    salida = json.loads(capsys.readouterr().out)
    assert [t["estado"] for t in salida[0]["tesis"]] == ["enlazada", "registro_invalido"]
    assert salida[0]["tesis"][0]["url"].endswith("/164618")
    assert codigo == 1
    main(["revisar", str(archivo), "--datos", datos, "--sin-tesis", "--formato", "json"])
    assert json.loads(capsys.readouterr().out)[0]["tesis"] == []


def test_cli_texto_y_markdown(tmp_path, capsys):
    archivo = tmp_path / "escrito.md"
    archivo.write_text("Es aplicable la jurisprudencia 2a./J. 58/2010.", encoding="utf-8")
    datos = str(RAIZ / "docs" / "data")
    main(["revisar", str(archivo), "--datos", datos])
    texto = capsys.readouterr().out
    assert "SINREG 2a./J. 58/2010 · Segunda Sala de la SCJN" in texto
    assert "Tesis: 1 (sin registro digital: 1)." in texto
    main(["revisar", str(archivo), "--datos", datos, "--formato", "markdown"])
    assert "## Tesis citadas" in capsys.readouterr().out
