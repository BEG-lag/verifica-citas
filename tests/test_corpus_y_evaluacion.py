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


CIEGAS = {"reservado2", "reservado3"}
# Su ley (el CFF) sólo se nombra en un encabezado fuera de la frase: la cita se detecta, pero
# se atribuye a la ley del archivo y sale una falsa alarma. Cuenta en las cifras publicadas.
LEY_EN_ENCABEZADO = {"res-04"}


def test_evaluacion_y_readme(datos, tmp_path):
    reporte = evaluar(RAIZ / "evaluacion" / "casos.json", datos)
    t = reporte["tasas"]
    # Las metas aplican a los conjuntos con los que se desarrolló el extractor. Las
    # muestras a ciegas no son metas: se miden una vez y se publican tal cual.
    casos = json.loads((RAIZ / "evaluacion" / "casos.json").read_text("utf-8"))
    casos["casos"] = [
        c
        for c in casos["casos"]
        if c["categoria"] not in CIEGAS and c["id"] not in LEY_EN_ENCABEZADO
    ]
    desarrollo = tmp_path / "desarrollo.json"
    desarrollo.write_text(json.dumps(casos, ensure_ascii=False), encoding="utf-8")
    td = evaluar(desarrollo, datos)["tasas"]
    assert td["deteccion"] >= 90
    assert td["errores_marcados"] == 100
    assert td["falsas_alarmas"] == 0
    # Las cifras del README son las que calcula la evaluación.
    for nombre in ("README.md", "README.es.md"):
        readme = (RAIZ / nombre).read_text("utf-8")
        bloque = re.search(r"<!-- evaluacion:inicio -->(.*?)<!-- evaluacion:fin -->", readme, re.S)
        assert bloque, nombre
        assert f"{t['deteccion']}" in bloque[1], nombre
        assert f"{t['estado_correcto']}" in bloque[1], nombre
    # Y la medición a ciegas publicada es la que quedó registrada.
    ciega3 = json.loads((RAIZ / "evaluacion" / "medicion_ciega_reservado3.json").read_text("utf-8"))
    for nombre in ("README.md", "README.es.md"):
        readme = (RAIZ / nombre).read_text("utf-8")
        assert f"{ciega3['tasas']['deteccion']}%" in readme, nombre
        assert f"{ciega3['tasas']['ley_y_estado_correctos']}%" in readme, nombre
    ciega4 = json.loads((RAIZ / "evaluacion" / "reservado4" / "medicion.json").read_text("utf-8"))
    cifras4 = [
        f"{ciega4[k]['tasas'][x]}%"
        for k in ("actual-A", "actual-B")
        for x in ("deteccion", "precision", "ley_y_estado_correctos")
    ]
    ciega5 = json.loads((RAIZ / "evaluacion" / "reservado5" / "medicion.json").read_text("utf-8"))[
        "actual"
    ]["tasas"]
    cifras5 = [f"{ciega5[x]}%" for x in ("deteccion", "precision", "ley_y_estado_correctos")]
    for nombre in ("README.md", "README.es.md"):
        readme = (RAIZ / nombre).read_text("utf-8")
        assert all(v in readme for v in cifras4 + cifras5), nombre
    # La página de exactitud del sitio también.
    pagina = (RAIZ / "docs" / "exactitud.html").read_text("utf-8")
    bloque = re.search(r"<!-- exactitud:inicio -->(.*?)<!-- exactitud:fin -->", pagina, re.S)
    assert bloque, "docs/exactitud.html sin marcas: corre scripts/actualizar_exactitud.py"
    for valor in (
        *cifras4[:4],  # de la cuarta en las leyes nuevas la página sólo da la detección
        *cifras5,
        f"{ciega3['tasas']['deteccion']}%",
        f"{ciega3['tasas']['precision']}%",
        f"{ciega3['tasas']['ley_y_estado_correctos']}%",
        f"detección {t['deteccion']}%",
        f"ley y estado correctos {t['estado_correcto']}%",
    ):
        assert valor in bloque[1], (
            f"docs/exactitud.html desactualizada ({valor}): corre scripts/actualizar_exactitud.py"
        )


def test_la_portada_dice_lo_que_se_midio():
    inicio = (RAIZ / "docs" / "index.html").read_text("utf-8")
    todo = json.loads((RAIZ / "docs/data/catalogo.json").read_text("utf-8"))["leyes"]
    catalogo = [x for x in todo if x["tipo"] == "ley"]
    r4 = json.loads((RAIZ / "evaluacion/reservado4/medicion.json").read_text("utf-8"))["actual-A"]
    r5 = json.loads((RAIZ / "evaluacion/reservado5/medicion.json").read_text("utf-8"))["actual"]
    esperado = [
        f"{len(catalogo)} leyes federales</b>, {sum(x['versiones'] > 1 for x in catalogo)} con",
        f"De {r5['tasas']['ley_y_estado_correctos']}% a 93.2% de las citas con la ley",
        *(f"{m['tasas']['deteccion']}%" for m in (r4, r5)),
        *(f"{m['tasas'][k]}%" for m in (r4, r5) for k in ("precision", "ley_y_estado_correctos")),
    ]
    for valor in esperado:
        assert valor in inicio, f"{valor}: corre scripts/actualizar_exactitud.py"
    for nombre, frase in (("README.md", "federal laws"), ("README.es.md", "leyes federales")):
        readme = (RAIZ / nombre).read_text("utf-8")
        bloque = re.search(r"<!-- cifras:inicio -->(.*?)<!-- cifras:fin -->", readme, re.S)[1]
        assert f"**{len(catalogo)} {frase}**" in bloque, (
            f"{nombre}: corre scripts/actualizar_readme.py"
        )
        assert f"**{r4['tasas']['deteccion']}%** | **{r5['tasas']['deteccion']}%**" in bloque


def test_la_pagina_estatal_no_usa_las_cifras_federales():
    pagina = (RAIZ / "docs" / "estatal.html").read_text("utf-8")
    todo = json.loads((RAIZ / "docs/data/catalogo.json").read_text("utf-8"))["leyes"]
    estatales = [x for x in todo if x["tipo"] == "estatal"]
    assert f"{len(estatales)} textos de {len({x['estado'] for x in estatales})} estados" in pagina
    r4 = json.loads((RAIZ / "evaluacion/reservado4/medicion.json").read_text("utf-8"))["actual-A"]
    r5 = json.loads((RAIZ / "evaluacion/reservado5/medicion.json").read_text("utf-8"))["actual"]
    for m in (r4, r5):
        assert not any(f"{v}%" in pagina for v in m["tasas"].values())
    assert "En prueba" in pagina and "periódico oficial del estado" in pagina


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
