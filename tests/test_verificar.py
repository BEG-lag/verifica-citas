"""Verificación de punta a punta con un repositorio git de juguete (sin red)."""

import json
import os
import re
import subprocess
from pathlib import Path

import pytest

from verifica_citas.extraer import extraer
from verifica_citas.indice import construir
from verifica_citas.verificar import ESTADOS, Datos, verificar, verificar_texto

FRONT = """---
title: Ley Federal del Trabajo
abbreviation: LFT
slug: lft
published_dof: 1970-04-01
---

# LEY FEDERAL DEL TRABAJO

"""

V1 = (
    FRONT
    + """##### Artículo 1o.

La ley rige las relaciones de trabajo.

##### Artículo 14.

No son objeto de protección:

I. Las ideas;

II. Los nombres;

III. Los formatos.

##### Artículo 15-A.

El trabajo en régimen de subcontratación es aquel...

## TRANSITORIOS

**Primero.** Esta ley entra en vigor...
"""
)

V2 = (
    FRONT
    + """##### Artículo 1o.

La ley rige las relaciones de trabajo.

##### Artículo 14.

No son objeto de protección:

I. Las ideas;

II. Se deroga.

III. Los formatos, y

IV. Los refranes.

##### Artículo 15-A.

Se deroga.

*Artículo derogado DOF 23-04-2021*

##### Artículo 20.

Se entiende por relación de trabajo...
"""
)


def _commit(repo: Path, texto: str, fecha: str, autor: str = "Diario Oficial") -> None:
    (repo / "leyes" / "lft.md").write_text(texto, encoding="utf-8")
    env = {
        **os.environ,
        "GIT_AUTHOR_DATE": f"{fecha}T12:00:00-06:00",
        "GIT_COMMITTER_DATE": f"{fecha}T12:00:00-06:00",
        "GIT_AUTHOR_NAME": autor,
        "GIT_AUTHOR_EMAIL": "dof@example.com",
        "GIT_COMMITTER_NAME": "Diario Oficial",
        "GIT_COMMITTER_EMAIL": "dof@example.com",
    }
    subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True, env=env)
    subprocess.run(["git", "-C", str(repo), "commit", "-qm", f"LFT {fecha}"], check=True, env=env)


@pytest.fixture(scope="module")
def datos(tmp_path_factory) -> Datos:
    repo = tmp_path_factory.mktemp("leyes-mx")
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    (repo / "leyes").mkdir()
    (repo / "data" / "reformas").mkdir(parents=True)
    (repo / "catalog.yml").write_text("laws:\n  - {key: lft, slug: lft, group: general}\n")
    reformas = {
        "decrees": [
            {"dof_date": "2019-05-01"},
            {"dof_date": "2021-04-23"},
            {"dof_date": "2026-11-01"},
        ]
    }
    (repo / "data" / "reformas" / "lft.json").write_text(json.dumps(reformas))
    _commit(repo, V1, "2019-05-01")
    _commit(repo, V2, "2021-07-31")
    destino = tmp_path_factory.mktemp("datos")
    construir(repo, destino)
    return Datos(destino)


def _estado(datos, texto, fecha=None):
    [c] = extraer(texto)
    return verificar(c, datos, fecha)


def test_vigente_hoy(datos):
    r = _estado(datos, "artículo 1o. de la LFT")
    assert r.estado == "vigente"
    assert "rige las relaciones" in r.texto_vigente


def test_derogado_y_reformado_despues(datos):
    assert _estado(datos, "artículo 15-A de la LFT").estado == "derogado"
    r = _estado(datos, "artículo 15-A de la LFT", "2020-01-01")
    assert r.estado == "reformado"
    assert "31-07-2021" in r.motivo


def test_no_existe_y_adicionado_despues(datos):
    assert _estado(datos, "artículo 999 de la LFT").estado == "no_existe"
    r = _estado(datos, "artículo 20 de la LFT", "2020-01-01")
    assert r.estado == "no_existe" and "a partir de la versión DOF 31-07-2021" in r.motivo


def test_fracciones(datos):
    assert _estado(datos, "fracción I del artículo 14 de la LFT").estado == "vigente"
    assert _estado(datos, "fracción II del artículo 14 de la LFT").estado == "derogado"
    assert (
        _estado(datos, "fracción IV del artículo 14 de la LFT", "2020-01-01").estado == "no_existe"
    )
    assert (
        _estado(datos, "fracción III del artículo 14 de la LFT", "2020-01-01").estado == "reformado"
    )
    r = _estado(datos, "fracción IX del artículo 14 de la LFT")
    assert r.estado == "no_existe" and "I a IV" in r.motivo


def test_antes_del_archivo_y_avisos(datos):
    assert _estado(datos, "artículo 1o. de la LFT", "2000-01-01").estado == "no_cubierta"
    r = _estado(datos, "artículo 1o. de la LFT", "2021-05-01")
    assert any("23-04-2021" in a for a in r.avisos)
    r = _estado(datos, "artículo 1o. de la LFT")
    assert any("01-11-2026" in a for a in r.avisos)  # reforma posterior a la última versión


def test_fuera_y_sin_ley(datos):
    estados = [
        r.estado for r in verificar_texto("artículo 5 de la LIVA y artículo 2 de esta Ley", datos)
    ]
    assert estados == ["no_cubierta", "sin_ley"]


def test_indice_compacto(datos):
    ley = datos.ley("lft")
    assert [v["dof"] for v in ley["versiones"]] == ["2019-05-01", "2021-07-31"]
    # El artículo 1o. no cambió: un solo tramo que cubre las dos versiones.
    assert ley["articulos"]["1"]["t"] == [[0, 1, ley["articulos"]["1"]["t"][0][2]]]


def test_fraccion_derogada_con_punto_y_guion():
    from verifica_citas.articulos import esta_derogado

    assert esta_derogado("XIII.- (Se deroga)")
    assert esta_derogado("VI.- (Se deroga)")
    assert not esta_derogado("XIV.- Cuando se trate de expedientes")


# ------------------------------------------------- entrada en vigor y correcciones

DECRETO = """## TRANSITORIOS

**Único.** Vigencia.

## ARTÍCULOS TRANSITORIOS DE DECRETOS DE REFORMA

### DECRETO por el que se derogan diversas disposiciones.

*Publicado en el Diario Oficial de la Federación el 13 de noviembre de 2026*

**Único.** El presente Decreto entrará en vigor el 1 de enero de 2027{salvo}.
"""
W1 = FRONT + "##### Artículo 1o.\n\nLa ley rige.\n\n##### Artículo 59.\n\nEl grupo optará.\n\n"
W1_CORREGIDA = W1.replace("La ley rige.", "La Ley rige.")
W2 = (
    FRONT
    + "##### Artículo 1o.\n\nLa Ley rige.\n\n"
    + "##### Artículo 59.\n\nDerogado.\n\n*Artículo derogado DOF 13-11-2026*\n\n"
    + "##### Artículo 60.\n\nNuevo.\n\n"
)


def _indice(tmp_path, *commits, reformas=("2026-11-13",)) -> Datos:
    repo = tmp_path / "leyes-mx"
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    (repo / "leyes").mkdir()
    (repo / "data" / "reformas").mkdir(parents=True)
    (repo / "catalog.yml").write_text("laws:\n  - {key: lft, slug: lft, group: general}\n")
    decretos = {"decrees": [{"dof_date": d} for d in reformas]}
    (repo / "data" / "reformas" / "lft.json").write_text(json.dumps(decretos))
    for c in commits:
        _commit(repo, *c)
    construir(repo, tmp_path / "datos")
    return Datos(tmp_path / "datos")


def test_reforma_publicada_que_no_esta_en_vigor(tmp_path):
    d = _indice(tmp_path, (W1, "2020-01-01"), (W2 + DECRETO.format(salvo=""), "2026-11-13"))
    assert d.ley("lft")["versiones"][1]["vigor"] == "2027-01-01"
    r = _estado(d, "artículo 59 de la LFT", "2026-12-18")
    assert r.estado == "reformado"
    assert "DOF 13-11-2026 (en vigor desde el 01-01-2027)" in r.motivo
    assert r.texto_fecha == "El grupo optará." and r.avisos == []
    r = _estado(d, "artículo 60 de la LFT", "2026-12-18")
    assert r.estado == "no_existe" and "en vigor desde el 01-01-2027" in r.motivo
    r = _estado(d, "artículo 59 de la LFT", "2027-01-01")
    assert (r.estado, r.derogado_desde) == ("derogado", "2026-11-13")


def test_entrada_en_vigor_con_excepciones_avisa(tmp_path):
    con = DECRETO.format(salvo=", salvo lo dispuesto en el artículo 60")
    d = _indice(tmp_path, (W1, "2020-01-01"), (W2 + con, "2026-11-13"))
    r = _estado(d, "artículo 59 de la LFT", "2026-12-18")
    assert r.estado == "reformado" and any("excepciones" in a for a in r.avisos)
    assert _estado(d, "artículo 59 de la LFT", "2027-01-02").avisos == []


def test_version_con_varios_decretos_no_se_difiere_completa(tmp_path):
    d = _indice(
        tmp_path,
        (W1, "2020-01-01"),
        (W2 + DECRETO.format(salvo=""), "2026-11-13"),
        reformas=("2024-05-05", "2026-11-13"),
    )
    v = d.ley("lft")["versiones"][1]
    assert "vigor" not in v and v["diferidos"] == [{"dof": "2026-11-13", "vigor": "2027-01-01"}]
    r = _estado(d, "artículo 59 de la LFT", "2026-12-18")
    assert r.estado == "derogado" and any("no estaban en vigor" in a for a in r.avisos)


def test_una_correccion_de_la_copia_no_es_una_version(tmp_path):
    d = _indice(tmp_path, (W1, "2020-01-01"), (W1_CORREGIDA, "2026-12-17", "Benjamín Esponda"))
    assert [v["dof"] for v in d.ley("lft")["versiones"]] == ["2020-01-01"]
    r = _estado(d, "artículo 1o. de la LFT", "2026-12-18")
    assert r.estado == "vigente" and r.texto_vigente == "La Ley rige."


def test_la_fecha_de_derogacion_es_la_del_decreto(datos):
    r = _estado(datos, "artículo 15-A de la LFT")
    assert r.derogado_desde == "2021-04-23" and r.derogado_version == "2021-07-31"
    assert "desde el DOF 23-04-2021" in r.motivo


def test_transitorio_pegado_al_ultimo_articulo():
    from verifica_citas.articulos import articulos_de_ley

    texto = (
        "##### Artículo 64.\n\nPagará el impuesto.\n\nARTÍCULO SEGUNDO. Se establecen las siguientes "
        "disposiciones transitorias de la Ley de Ingresos sobre Hidrocarburos:\n\nI. Vigencia.\n"
    )
    [a] = articulos_de_ley(texto)[1]
    assert a.texto == "Pagará el impuesto."


def test_remisiones_publicadas_coinciden_con_la_revision():
    raiz = Path(__file__).resolve().parents[1]
    d = json.loads((raiz / "docs" / "data" / "remisiones.json").read_text("utf-8"))
    actuales = [r for r in d["remisiones"] if not r["rota_desde"]]
    assert d["total"] == len(actuales)
    assert d["articulos"] == len({(r["ley"], r["articulo"]) for r in actuales})
    assert all(r["ley"] != "lih" for r in d["remisiones"])
    for nombre in ("README.md", "README.es.md"):
        bloque = (raiz / nombre).read_text("utf-8").split("<!-- remisiones:inicio -->")[1]
        assert (
            bloque.split("<!-- remisiones:fin -->")[0].strip().startswith(f"**[{d['articulos']} ")
        )


def test_errata_de_romano_en_versiones_antiguas_no_es_reforma(tmp_path):
    antes = (
        FRONT
        + "##### Artículo 539.\n\nAtribuciones:\n\nI. Uno;\n\nII. Dos;\n\nIII. Tres;\n\nlV. Cuatro.\n"
    )
    d = _indice(tmp_path, (antes, "2020-01-01"), (antes.replace("lV.", "IV."), "2026-11-13"))
    for cita in ("artículo 539 de la LFT", "artículo 539, fracción IV, de la LFT"):
        assert _estado(d, cita, "2025-06-01").estado == "vigente"


def test_articulo_con_guion_no_es_el_articulo_base(tmp_path):
    # LFPCA: 58-1 (vía sumaria) no es el 58 (cumplimiento de sentencias).
    ley = FRONT + "##### Artículo 58.\n\nSentencias.\n\n##### Artículo 58-1.\n\nVía sumaria.\n"
    d = _indice(tmp_path, (ley, "2020-01-01"))
    assert _estado(d, "artículo 58 de la LFT").texto_vigente == "Sentencias."
    assert _estado(d, "artículo 58-1 de la LFT").texto_vigente == "Vía sumaria."
    assert _estado(d, "artículo 58-2 de la LFT").estado == "no_existe"


def test_marca_de_imagen_y_l_minuscula_no_son_reforma(tmp_path):
    # LISR 96: leyes-mx empezó a marcar las tablas que son imagen; la ley no cambió.
    marca = "[Imagen en el documento original: su contenido no se incluye en este texto]"
    antes = FRONT + "##### Artículo 96.\n\nConforme a la tabla:\n\nl. Uno.\n"
    despues = FRONT + f"##### Artículo 96.\n\nConforme a la tabla:\n\n{marca}\n\nI. Uno.\n"
    d = _indice(tmp_path, (antes, "2020-01-01"), (despues, "2026-11-13"))
    r = _estado(d, "artículo 96 de la LFT", "2025-06-01")
    assert r.estado == "vigente" and marca in r.texto_vigente


def test_imagen_transcrita_no_es_reforma_y_se_muestra_sin_comentarios(tmp_path):
    marca = "[Imagen en el documento original: su contenido no se incluye en este texto]"
    tabla = "TARIFA\n\n| A | B |\n|---|---|\n| 0.01 | 1.92% |"
    cuerpo = FRONT + "##### Artículo 96.\n\nLa siguiente:\n\n{}MRU {}\n\nSigue.\n"
    sin_marca = cuerpo.format("", "")
    con_marca = cuerpo.format(marca + "\n\n", "[imagen]")
    transcrita = cuerpo.format(
        f"<!-- imagen:64654c2be6b5bbb1 -->\n\n*Transcripción.*\n\n{tabla}\n\n<!-- /imagen -->\n\n",
        "<!-- imagen:d6222138b2f705a1-0-0-57-0 -->= (D) - AC<!-- /imagen -->",
    )
    d = _indice(
        tmp_path, (sin_marca, "2020-01-01"), (con_marca, "2021-11-12"), (transcrita, "2026-11-13")
    )
    r = _estado(d, "artículo 96 de la LFT", "2020-06-01")
    assert r.estado == "vigente"
    assert tabla in r.texto_vigente and "MRU = (D) - AC" in r.texto_vigente
    assert "<!--" not in r.texto_vigente and "\n\n\n" not in r.texto_vigente
    # Un cambio fuera de la imagen sí cuenta.
    otra = _indice(
        tmp_path / "otra",
        (con_marca, "2021-11-12"),
        (transcrita.replace("Sigue", "Cambia"), "2026-11-13"),
    )
    assert _estado(otra, "artículo 96 de la LFT", "2022-01-01").estado == "reformado"


def test_etiquetas_de_todo_el_corpus_federal():
    from verifica_citas.articulos import leer_etiqueta

    for texto, clave, etiqueta in (
        ("ARTÍCULO 58-15.", "58-15", "58-15"),
        ("Artículo 195-Z-11 Bis.", "195-z-11-bis", "195-Z-11 Bis"),
        ("Artículo 77 bis 35 A.", "77-bis-35-a", "77 Bis 35-A"),
        ("Artículo 26-LL.", "26-ll", "26-LL"),
        ("Artículo 135 Sexties.", "135-sexies", "135 Sexies"),
        ("ARTICULO 1/o BIS.", "1-bis", "1 Bis"),
        ("Artículo 1,000.", "1000", "1000"),
        ("Artículo 78 Quinquiesdecies.", "78-quindecies", "78 Quindecies"),
    ):
        e = leer_etiqueta(texto)
        assert (e.clave, e.texto) == (clave, etiqueta)


def test_una_ley_con_nombre_pero_sin_indice_no_truena(datos):
    r = _estado(datos, "artículo 10 de la LIVA")
    assert r.estado == "no_cubierta" and "índice" in r.motivo


def test_encabezado_que_quedaba_en_el_articulo_no_es_reforma(tmp_path):
    # LFT 522 («TITULO ONCE») y LFCE 145 («ARTÍCULO SEGUNDO.- ……»).
    base = FRONT + "##### Artículo 1o.\n\nUno.\n\n##### Artículo 2o.\n\nDos."
    antes = base.replace("Uno.", "Uno.\n\nTITULO ONCE\n\nAutoridades del Trabajo") + (
        "\n\nARTÍCULO SEGUNDO.- ……….\n"
    )
    d = _indice(tmp_path, (antes, "2020-01-01"), (base + "\n", "2026-11-13"))
    for n in ("1o", "2o"):
        assert _estado(d, f"artículo {n}. de la LFT", "2025-06-01").estado == "vigente"


def test_articulos_numerados_con_palabras():
    """Ley para Conservar la Neutralidad del País: «ARTICULO PRIMERO.», sin números."""
    from verifica_citas.articulos import articulos_de_ley

    ley = "# LEY\n\n## ARTICULO PRIMERO.\n\nUno.\n\n## ARTICULO SEGUNDO.\n\nSe deroga.\n\n## TRANSITORIOS\n\n## ARTICULO TERCERO.\n\nNo.\n"
    assert [(a.clave, a.texto) for a in articulos_de_ley(ley)[1]] == [
        ("1", "Uno."),
        ("2", "Se deroga."),
    ]
    compuesto = articulos_de_ley("## Artículo Décimo Segundo.\n\nTexto.\n")[1]
    assert [a.clave for a in compuesto] == ["12"]
    # Con un solo artículo numerado, el de palabras es del decreto.
    mixta = "## Artículo 1.\n\nUno.\n\n## ARTÍCULO SEGUNDO.\n\nDel decreto.\n"
    assert [a.clave for a in articulos_de_ley(mixta)[1]] == ["1"]


def test_version_anterior_a_1970_conserva_su_fecha():
    """Git no acepta fechas anteriores a 1970: el índice toma la del asunto del commit."""
    raiz = Path(__file__).resolve().parents[1]
    catalogo = json.loads((raiz / "docs/data/catalogo.json").read_text("utf-8"))
    primeras = {ley["slug"]: ley["primera"] for ley in catalogo["leyes"]}
    assert "1970-01-01" not in primeras.values()
    assert primeras["lcnp"] == "1939-11-10"  # Ley para Conservar la Neutralidad del País


def test_los_reglamentos_no_se_confunden_con_su_ley():
    from verifica_citas.extraer import extraer
    from verifica_citas.verificar import Datos, verificar

    datos = Datos(Path(__file__).resolve().parents[1] / "docs" / "data")

    def revisar(texto):
        return [
            (c.ley.slug, c.articulo, verificar(c, datos, "2026-12-18").estado)
            for c in extraer(texto)
        ]

    assert revisar(
        "artículo 96 de la LISR y 45 del Reglamento de la Ley del Impuesto sobre la Renta"
    ) == [("lisr", "96", "vigente"), ("reg_lisr", "45", "vigente")]
    assert revisar("el artículo 196 del RACERF") == [("reg_lss_macerf", "196", "vigente")]
    assert revisar("artículo 900 del Reglamento de la Ley Aduanera")[0][2] == "no_existe"
    # Abrogado, interior o que no existe: nunca se toma por la ley.
    for nombre in (
        "Reglamento de la Ley de Hidrocarburos",
        "Reglamento Interior de la Secretaría de Economía",
        "Reglamento de la Ley Federal del Trabajo",
    ):
        assert revisar(f"artículo 7 del {nombre}") == [(None, "7", "no_cubierta")], nombre


def test_los_textos_estatales():
    from verifica_citas.extraer import extraer
    from verifica_citas.indice import _auditoria
    from verifica_citas.verificar import Datos, verificar

    raiz = Path(__file__).resolve().parents[1]
    datos = Datos(raiz / "docs" / "data")
    for caso in json.loads((raiz / "tests/fixtures/estatales.json").read_text("utf-8")):
        citas = extraer(caso["texto"])
        res = [verificar(c, datos, caso["fecha"] or "2026-12-19") for c in citas]
        obtenido = [[c.ley.slug, c.articulo, r.estado] for c, r in zip(citas, res, strict=True)]
        assert obtenido == caso["esperado"], caso["texto"]
        for c, r in zip(citas, res, strict=True):
            if c.ley.slug and "fuente" in datos.ley(c.ley.slug):
                # Sale en el periódico oficial del estado, no en el DOF, y se dice de dónde viene.
                assert "DOF" not in r.motivo
                assert any("con corte al" in a for a in r.avisos)
    # La auditoría de vigencia llega a cada cita.
    [cita] = extraer("artículo 1 de la Ley de Hacienda del Estado de Tabasco")
    ley = {**datos.ley("tabasco_ley_de_hacienda")}
    ley["auditoria"] = _auditoria(
        {"audit": "atrasado", "captured": "2026-12-19", "congress_last_reform": "2026-12-12"}
    )
    datos._leyes["tabasco_ley_de_hacienda"] = ley
    r = verificar(cita, datos)
    assert r.comentar and any("no incluye" in a for a in r.avisos)
    [procesal] = extraer("artículo 1 del Código de Procedimientos Civiles del Estado de Chiapas")
    assert any("01-04-2027" in a for a in verificar(procesal, datos).avisos)


def test_reforma_estatal_que_aun_no_rige():
    """El texto nuevo ya está, pero hasta el 31-12-2026 se usa el anterior (historial/)."""
    from verifica_citas.extraer import extraer
    from verifica_citas.verificar import Datos, verificar

    datos = Datos(Path(__file__).resolve().parents[1] / "docs" / "data")
    [cita] = extraer("artículo 36 del Código Fiscal del Estado de Tabasco")
    antes = verificar(cita, datos, "2026-12-20")
    assert antes.version_fecha == "2025-12-24" and antes.estatal
    assert any("01-01-2027" in a for a in antes.avisos)
    assert not any("DOF" in t for t in [antes.motivo, *antes.avisos])
    despues = verificar(cita, datos, "2027-01-02")
    assert despues.version_fecha == "2026-12-12"


def test_numeraciones_estatales():
    """Cada forma de numerar llega al artículo correcto, escrita como la escribe un abogado."""
    from verifica_citas.extraer import extraer
    from verifica_citas.verificar import Datos, verificar

    datos = Datos(Path(__file__).resolve().parents[1] / "docs" / "data")
    casos = [
        ("artículo 2448 D del Código Civil para el Distrito Federal", "2448-d"),
        ("artículos 2448 D y 2448 E del Código Civil para la Ciudad de México", "2448-d"),
        ("artículo 47-AA de la Ley General de Hacienda del Estado de Yucatán", "47-aa"),
        ("artículo 1053 Bis II del Código Civil para el Estado de Nuevo León", "1053-bis-ii"),
        ("artículo 2.325.1 del Código de Procedimientos Civiles del Estado de México", "2.325.1"),
        ("artículo 52 Tricies de la Ley de Hacienda para el Estado de Tamaulipas", "52-tricies"),
    ]
    for texto, clave in casos:
        cita = extraer(texto)[0]
        r = verificar(cita, datos)
        assert (cita.articulo, r.estado) == (clave, "vigente"), texto
    # Sin un 123-A, «123 A» es el apartado A; y un número que no existe sigue sin existir.
    [c] = extraer("artículo 123 A de la Constitución")
    r = verificar(c, datos)
    assert (r.cita.articulo, r.cita.apartado, r.estado) == ("123", "A", "vigente")
    [c] = extraer("artículo 2448 Z del Código Civil para el Distrito Federal")
    assert verificar(c, datos).estado == "no_existe"
    # Los juicios de la justicia de paz vuelven a numerar desde el 1: se avisa.
    [c] = extraer("artículo 30 del Código de Procedimientos Civiles para el Distrito Federal")
    assert any("más de un artículo" in a for a in verificar(c, datos).avisos)


def test_numero_repetido_y_derogado():
    """Ley de Premios: «Artículos 60 a 68. Se derogan» y, después, un 64 que sí rige."""
    from verifica_citas.extraer import extraer
    from verifica_citas.verificar import Datos, verificar

    datos = Datos(Path(__file__).resolve().parents[1] / "docs" / "data")
    [c] = extraer("artículo 64 de la Ley de Premios, Estímulos y Recompensas Civiles")
    r = verificar(c, datos)
    assert r.estado == "vigente" and "Mérito Cívico" in r.texto_vigente


def test_leyes_estatales_que_no_se_adivinan():
    from verifica_citas.extraer import extraer
    from verifica_citas.leyes import catalogo_de
    from verifica_citas.verificar import Datos, verificar

    cat = catalogo_de(
        {
            "corpus": {
                "jalisco_ley_del_agua": {
                    "titulo": "Ley del Agua para el Estado de Jalisco y sus Municipios",
                    "nombres": ["Ley del Agua del Estado de Jalisco"],
                    "abreviaturas": [],
                },
                "jalisco_ingresos": {
                    "titulo": "Ley de Ingresos del Municipio de Tonalá, Jalisco para el ejercicio fiscal 2026",
                    "nombres": ["Ley de Ingresos del Municipio de Tonalá, Jalisco"],
                    "abreviaturas": [],
                },
            },
            "fuera": [
                {
                    "nombres": ["Ley del Agua"],
                    "abreviaturas": [],
                    "nota": "hay leyes con ese nombre en Jalisco y Sonora. Indica la entidad.",
                    "ambigua": True,
                }
            ],
        }
    )

    def ley(texto):
        [c] = extraer(f"artículo 5 de la {texto}", cat=cat)
        return c.ley.tipo, c.ley.slug

    agua = ("corpus", "jalisco_ley_del_agua")
    assert ley("Ley del Agua del Estado de Jalisco") == agua
    # Otro orden, otros artículos, minúsculas: mismas palabras.
    assert ley("Ley de Aguas del Estado de Sonora") != agua
    assert ley("Ley de agua para Jalisco") == agua
    assert ley("Ley del Agua") == ("fuera", None)
    assert ley("Ley del Agua del Estado de Chiapas") == ("desconocida", None)
    tonala = "Ley de Ingresos del Municipio de Tonalá, Jalisco, para el ejercicio fiscal"
    assert ley(f"{tonala} 2026") == ("corpus", "jalisco_ingresos")
    assert ley(f"{tonala} de 2019") == ("desconocida", None)

    [c] = extraer("artículo 5 de la Ley del Agua", cat=cat)
    datos = Datos(Path(__file__).resolve().parents[1] / "docs" / "data")
    r = verificar(c, datos)
    assert r.estado == "sin_ley" and "Indica la entidad" in r.motivo
    [c] = extraer("artículo 5 del Código Fiscal del Distrito Federal")
    assert any("«Distrito Federal»" in a for a in verificar(c, datos).avisos)


def test_derogado_con_su_decreto():
    from verifica_citas.articulos import esta_derogado

    for si in (
        "Se deroga.",
        "Derogado. (Decreto No. LXII-256, P.O. No. 82, del 9 de julio de 2014).",
        "Derogado. (Según Decreto No. 613 de 26 de julio de 2016, publicado en el Periódico Oficial "
        "“El Estado de Sinaloa” No. 101 de 19 de agosto de 2016).",
        "Derogado.\n\n*REFORMA VIGENTE.- Derogado por artículo segundo del Decreto No. 2498*",
        "(DEROGADO, P.O. 29 DE DICIEMBRE DE 2000)\n\nC A P I T U L O I V\n\nPOR CERTIFICACIONES",
        "(DEROGADO POR EL ARTÍCULO CUARTO TRANSITORIO DEL CÓDIGO DE PROCEDIMIENTOS ADMINISTRATIVOS, G.G. 7 DE FEBRERO DE 1997)",
        "·(DEROGADO, B.O. 31 DE MAYO DE 2026)",
        "(DEROGADO, G.G. 19 DE FEBRERO DE 2009)\n\nNombramiento de perito",
        "(DEROGADO, P.O. 15 DE DICIEMBRE DE 2015)\n\nN. DE E. EN RELACIÓN CON LA ENTRADA EN VIGOR DE LA "
        "PRESENTE DEROGACIÓN, VÉASE TRANSITORIO PRIMERO.\n\nCAPÍTULO II\n\nDe la prelación",
        "*Artículo reformado POG 5 de julio de 1997 (Decreto 179), y derogado 1 de junio de 2016*",
        "…\n\n*Artículo derogado POG 17 de agosto de 2022 (Decreto 114*",
        "*Derogado POG 15-07-2017*",
        "*Adicionado POG 03-12-2014*\n\n*Derogado POG 27-01-2018*",
        "Derogado.\n\n*NOTAS:*\n\n*REFORMA VIGENTE.- Derogado por artículo primero del Decreto No. 1962. "
        "Antes decía:*\n\nLos partidos políticos tendrán derecho a un representante.",
        "[Derogados mediante Decreto No. 1030-98 II P.O. publicado en el P.O.E. No. 51 del 27 de junio de 1998]",
        "(Se deroga). (Decreto No. LIX-916, P.O. No. 80, del 04 julio de 2007).",
        "1\\. Derogado.",
        "Derogado. I. Derogada. II. Derogada.",
        "Se deroga.\n\nC A P Í T U L O I V\n\nD E L C E N T R O",
        "Integración\n\nSe deroga.\n\n*Artículo adicionado DO 19-12-2023/ derogado 28-08-2025*",
        "Consejo de Trasplantes. Comisiones. Se deroga.",
        "Causas de divorcio necesario\n\nDerogado",
        "Se deroda.",
        "S e d e r o g a",
        "SE SUPRIME",
    ):
        assert esta_derogado(si), si
    for no in (
        "(DEROGADO PRIMER PÁRRAFO, P.O. 12 DE MARZO DE 2024)\n\nEl ajuar del hogar conyugal es de ambos.",
        "Derogado el segundo párrafo por el decreto 12, publicado en el Periódico Oficial del 3 de mayo.",
        "Se derogan las disposiciones que se opongan a esta ley, salvo las de carácter fiscal y penal.",
        "(DEROGADO, P.O. 1 DE MAYO DE 2012)\n\nEl juez oirá a las partes.",
        "Los poderes se tendrán por derogados cuando lo pida el mandante.",
        "*Artículo reformado DOF 01-05-2019*",
        "*Fracción derogada DOF 01-05-2019*",
        "Derogado P.O. 7005 Spto. L 24-Oct-2009\n\nLa estructura tarifaria debe establecer criterios de "
        "equidad.\n\n*Reformado P.O. 7005 Spto. L 24-Oct-2009*",
        "Al asignar responsabilidades a los Secretarios, el Presidente deberá hacerlo de manera "
        "equitativa.\n\nDerogado.",
        "1\\. Derogado.\n\n2\\. Los juicios electorales se resolverán antes del día quince.",
        "Derogado. En los casos previstos por esta ley, el juez resolverá de plano.",
        "",
    ):
        assert not esta_derogado(no), no


def test_derogacion_dudosa():
    """El texto se contradice: no se afirma que esté derogado, pero se avisa."""
    from verifica_citas.articulos import derogacion_dudosa

    for si in (
        "(DEROGADO, P.O. 1 DE MAYO DE 2012)\n\nEl juez oirá a las partes.",
        "La Secretaría tendrá las siguientes atribuciones.\n\n*ARTÍCULO DEROGADO P.O. 27 DE DICIEMBRE DE 2024*",
    ):
        assert derogacion_dudosa(si), si
    for no in (
        "Se deroga.",
        "Se derogan todas las leyes expedidas con anterioridad sobre división territorial.",
        "El juez oirá a las partes.\n\n*Artículo derogado DOF 20-04-1943. Adicionado DOF 22-07-1993*",
        "El juez oirá a las partes.\n\n*Párrafo derogado DOF 20-04-1943*",
    ):
        assert not derogacion_dudosa(no), no


def test_derogados_de_cada_entidad():
    """Una muestra de las 32: un artículo derogado nunca sale vigente, diga como lo diga su congreso."""
    from verifica_citas.articulos import esta_derogado, quitar_notas
    from verifica_citas.extraer import Cita, LeyCitada
    from verifica_citas.leyes import catalogo
    from verifica_citas.verificar import Datos, verificar

    raiz = Path(__file__).resolve().parents[1]
    datos, cat = Datos(raiz / "docs" / "data"), catalogo()
    muestra = json.loads((raiz / "tests/fixtures/derogados.json").read_text("utf-8"))
    assert len({m["estado"] for m in muestra}) == 32
    for m in muestra:
        ley = LeyCitada(tipo="corpus", ley=cat.por_slug[m["ley"]])
        clave = m["articulo"]
        cita = Cita(inicio=0, fin=1, texto="", articulo=clave, etiqueta=clave, ley=ley)
        assert verificar(cita, datos).estado == "derogado", m
    # Y en todo el acervo: lo que empieza con «derogado» y no se reconoce debe ser excepcional.
    dudosos = total = 0
    for x in datos.catalogo["leyes"]:
        if x["tipo"] != "estatal":
            continue
        ley = datos.ley(x["slug"])
        for art in ley["articulos"].values():
            texto = ley["textos"][art["t"][-1][2]]
            if re.match(r"\W*(?:se )?derog", quitar_notas(texto), re.IGNORECASE):
                total += 1
                dudosos += not esta_derogado(texto)
    assert total > 10_000 and dudosos < 30, (total, dudosos)


def test_reforma_estatal_publicada_que_falta():
    """El periódico oficial ya la publicó y el congreso aún no la incorpora (pending_reforms)."""
    from verifica_citas.extraer import extraer
    from verifica_citas.indice import _auditoria
    from verifica_citas.verificar import Datos, verificar

    datos = Datos(Path(__file__).resolve().parents[1] / "docs" / "data")
    slug = "cdmx_codigo_penal"
    reforma = {
        "published": "2026-12-16",
        "gazette": "Gaceta Oficial de la Ciudad de México",
        "in_force": "2026-12-17",
        "articles": ["125", "209 Quáter"],
    }

    def revisar(articulo, fecha="2026-12-20", **cambios):
        pendientes = [{k: v for k, v in {**reforma, **cambios}.items() if v is not None}]
        front = {"audit": "atrasado", "captured": "2026-12-19", "pending_reforms": pendientes}
        datos._leyes[slug] = {**datos.ley(slug), "auditoria": _auditoria(front)}
        [cita] = extraer(f"artículo {articulo} del Código Penal para el Distrito Federal")
        r = verificar(cita, datos, fecha)
        return r, " ".join(r.avisos)

    r, avisos = revisar("125")
    assert r.estado == "no_cubierta" and r.comentar and r.texto_fecha
    assert "(Gaceta Oficial de la Ciudad de México, 16-12-2026; rige desde el 17-12-2026)" in avisos
    assert "ATENCIÓN: el decreto del 16-12-2026 cambia, agrega o deroga el artículo 125. " in avisos
    # El decreto no lo toca: se avisa, pero no se comenta en Word.
    r, avisos = revisar("1")
    assert not r.comentar and "aún no incluye" in avisos
    assert "El decreto no menciona el artículo 1." in avisos and "ATENCIÓN" not in avisos
    # Lo agregó la reforma: no se dice que no existe, salvo que aún no rija en esa fecha.
    r, avisos = revisar("209 Quáter")
    assert r.estado == "no_cubierta" and r.comentar and "aún no la incluye" in r.motivo
    r, avisos = revisar("125", in_force="2027-01-01")
    assert r.estado == "vigente" and r.comentar and "desde el 01-01-2027" in avisos
    r, avisos = revisar("209 Quáter", in_force="2027-01-01", decree="410")
    assert r.estado == "no_existe" and "el decreto 410 del 16-12-2026" in avisos
    assert "desde el 01-01-2027. Léelo" in avisos
    # Sin el decreto completo no se afirma qué toca ni desde cuándo.
    r, avisos = revisar("1", in_force=None, articles=None)
    assert r.comentar and "confirma desde cuándo rige" in avisos
    assert "no menciona" not in avisos


def test_avisos_propios_de_un_articulo_estatal():
    """article_notes: palabras que invalidó la Suprema Corte y fuentes que se contradicen."""
    from verifica_citas.extraer import extraer
    from verifica_citas.verificar import Datos, verificar

    datos = Datos(Path(__file__).resolve().parents[1] / "docs" / "data")

    def revisar(texto, fecha="2026-12-24"):
        [cita] = extraer(texto)
        return verificar(cita, datos, fecha)

    r = revisar("artículo 155 de la Ley de Movilidad Sustentable y Transporte de Baja California")
    propios = [a for a in r.avisos if "Suprema Corte declaró" in a]
    assert r.estado == "vigente" and r.comentar
    assert r.rotulo == "Una parte está invalidada"
    assert len(propios) == 1 and "palabras obscenas u ofensivas»" in propios[0]
    # Con sólo la nota del propio texto (aviso genérico), la etiqueta es la misma; también en las federales.
    for cita in (
        "artículo 29 de la Constitución Política de la Ciudad de México",
        "artículo 167 del Código Nacional de Procedimientos Penales",
    ):
        r = revisar(cita)
        assert (r.estado, r.rotulo) == ("vigente", "Una parte está invalidada"), r.motivo
    # Dos partes inválidas, dos avisos; el genérico ya no sale.
    r = revisar("artículo 70 Bis de la Ley de Gobierno de los Municipios del Estado de Yucatán")
    propios = [a for a in r.avisos if "Suprema Corte declaró" in a]
    assert ["fracción V:" in a for a in propios] == [True, False] and "fracción VI:" in propios[1]
    # La Corte lo invalidó completo, aunque el congreso conserva el texto.
    r = revisar("artículo 13 del Código Penal de Coahuila de Zaragoza")
    assert r.estado == "invalido" and "143/2017" in r.motivo
    # La Corte lo da por derogado y el congreso lo publica: no se afirma ninguna de las dos cosas.
    r = revisar("artículo 27 del Código Civil del Estado de Yucatán")
    assert (r.estado, r.rotulo) == ("no_cubierta", "Las fuentes se contradicen")
    assert r.comentar and "Confírmalo en el periódico oficial. La cita no se verificó." in r.motivo
    assert revisar("artículo 54 del Código Civil del Estado de Yucatán").estado == "derogado"


def test_excepciones_de_una_reforma_pendiente():
    from verifica_citas.indice import _auditoria

    reforma = {
        "published": "2026-12-08",
        "gazette": "Diario Oficial del Estado de Yucatán",
        "in_force": "2026-12-09",
        "exceptions": "El art. 64 entra en vigor en agosto de 2027.",
    }
    aviso, *_ = _auditoria(
        {"audit": "atrasado", "captured": "2026-12-19", "pending_reforms": [reforma]}
    )["avisos"]
    assert "rige desde el 09-12-2026; el art. 64 entra en vigor en agosto de 2027)." in aviso


def test_el_aviso_de_reforma_sale_aunque_haya_otro():
    """El 47 de esa ley está repetido en el texto y además lo toca la reforma."""
    from verifica_citas.extraer import extraer
    from verifica_citas.verificar import Datos, verificar

    datos = Datos(Path(__file__).resolve().parents[1] / "docs" / "data")
    [cita] = extraer("artículo 47 de la Ley General de Hacienda del Estado de Yucatán")
    avisos = " ".join(verificar(cita, datos, "2026-12-20").avisos)
    assert "más de un artículo con el número 47" in avisos
    assert "ATENCIÓN: el decreto 263/2026" in avisos


def test_donde_se_aplica_ya_el_codigo_nacional():
    from verifica_citas.indice import _auditoria

    front = {"audit": "coincide", "captured": "2026-12-19", "last_reform": "2024-09-20"}
    front["superseded_by"] = "CNPCF"
    avisos = _auditoria({**front, "superseded_note": "En Querétaro, desde el 10-09-2026."})[
        "avisos"
    ]
    assert avisos == [*_auditoria(front)["avisos"], "En Querétaro, desde el 10-09-2026."]


def test_casos_de_la_auditoria():
    """Formas de citar de escritos reales y normas invalidadas (auditoría del 22-12-2026).

    ``pendientes`` guarda los que el programa todavía no resuelve: no se exigen.
    """
    from verifica_citas.extraer import extraer
    from verifica_citas.verificar import Datos, verificar

    raiz = Path(__file__).resolve().parents[1]
    datos = Datos(raiz / "docs" / "data")
    casos = json.loads((raiz / "tests/fixtures/auditoria.json").read_text("utf-8"))["casos"]
    for caso in casos:
        res = [verificar(c, datos, caso["fecha"]) for c in extraer(caso["texto"])]
        if caso.get("invalidez"):
            for r in res:
                avisa = any("Suprema Corte declar" in a or "Cámara" in a for a in r.avisos)
                assert r.estado != "vigente" or avisa, caso["texto"]
            continue
        obtenido = [
            [
                r.cita.ley.slug,
                r.cita.articulo,
                r.cita.apartado,
                r.cita.fraccion,
                r.cita.inciso,
                r.estado,
            ]
            for r in res
        ]
        assert sorted(map(str, obtenido)) == sorted(map(str, caso["esperado"])), caso["texto"]


def test_acentos_separados_conservan_la_posicion():
    import unicodedata

    from verifica_citas.extraer import extraer

    texto = unicodedata.normalize("NFD", "Según el artículo 5 de la Constitución, así es.")
    [cita] = extraer(texto)
    assert cita.ley.slug == "cpeum"
    assert (
        texto[cita.inicio : cita.fin]
        == cita.texto
        == unicodedata.normalize("NFD", "artículo 5 de la Constitución")
    )


def test_etiqueta_no_calla_una_reforma_pendiente():
    """Si se sabe de una reforma sin incorporar, la etiqueta no puede decir que no hay."""
    datos = Datos(Path(__file__).resolve().parents[1] / "docs" / "data")
    vistas = 0
    for ley in datos.catalogo["leyes"]:
        auditoria = datos.ley(ley["slug"]).get("auditoria") or {}
        for reforma in auditoria.get("reformas") or []:
            for clave in reforma.get("articulos", [])[:3]:
                [r] = [
                    x
                    for x in verificar_texto(
                        f"Conforme al artículo {clave} de {ley['titulo']}.", datos, "2026-12-23"
                    )
                    if x.cita.articulo == clave
                ][:1] or [None]
                if r is None or r.cita.ley.slug != ley["slug"]:
                    continue
                vistas += 1
                assert r.etiqueta_estado != ESTADOS["vigente"], (ley["slug"], clave, r.motivo)
    assert vistas > 20


@pytest.mark.parametrize(
    ("cita", "rotulo"),
    [
        (
            "artículo 97 de la Constitución Política del Estado Libre y Soberano de Tlaxcala",
            "Hay más de un artículo con ese número",
        ),
        (
            "artículo 108 del Código de Familia para el Estado de Sonora",
            "Una nota dice que se derogó",
        ),
    ],
)
def test_etiqueta_dice_si_el_propio_texto_deja_dudas(cita, rotulo):
    datos = Datos(Path(__file__).resolve().parents[1] / "docs" / "data")
    [r] = verificar_texto(f"Conforme al {cita}.", datos, "2026-12-23")
    assert (r.estado, r.etiqueta_estado) == ("vigente", rotulo)


@pytest.fixture(scope="module")
def publicados():
    return Datos(Path(__file__).resolve().parents[1] / "docs" / "data")


def _revisar(datos, texto, fecha):
    [cita] = extraer(texto)
    r = verificar(cita, datos, fecha)
    return r, " ".join(r.avisos)


def test_reforma_federal_que_la_camara_aun_no_consolida(publicados, monkeypatch):
    lgs = publicados.ley("lgs")
    reforma = {"decreto": "del DOF 22-12-2026", "publicada": "2026-12-22", "rige": "2026-12-23"}
    reforma |= {
        "nota": "Lo financiero, desde el 01-01-2027.",
        "articulos": ["77-bis-5", "77-bis-35-k"],
    }
    versiones = [v for v in lgs["versiones"] if v["dof"] < "2026-12-22"]
    ley = {**lgs, "versiones": versiones, "por_consolidar": [reforma]}
    monkeypatch.setitem(publicados._leyes, "lgs", ley)

    r, avisos = _revisar(publicados, "artículo 77 bis 5 de la Ley General de Salud", "2026-12-23")
    assert (r.estado, r.rotulo) == ("no_cubierta", "Hay una reforma que este texto no incluye")
    assert r.comentar and "Lo financiero" in avisos
    # Un artículo que agrega el decreto no se da por inexistente.
    r, _ = _revisar(publicados, "artículo 77 bis 35 K de la Ley General de Salud", "2026-12-23")
    assert r.estado == "no_cubierta"
    # Los demás quedan igual, y se dice que el decreto no los menciona.
    r, avisos = _revisar(publicados, "artículo 2 de la Ley General de Salud", "2026-12-23")
    assert r.estado == "vigente" and not r.rotulo and not r.comentar
    assert "reforma esta ley y no menciona el artículo 2." in avisos
    # Si todavía no rige, el texto del archivo es el que aplica.
    monkeypatch.setitem(
        publicados._leyes, "lgs", {**ley, "por_consolidar": [reforma | {"rige": "2099-01-01"}]}
    )
    r, _ = _revisar(publicados, "artículo 77 bis 5 de la Ley General de Salud", "2026-12-23")
    assert (r.estado, r.rotulo) == ("vigente", "Una reforma lo cambia el 01-01-2099")


def test_ley_nueva_que_todavia_no_rige(publicados):
    texto = (
        "artículo 3 de la Ley General en materia de Bienestar, Cuidado y Protección de los Animales"
    )
    r, avisos = _revisar(publicados, texto, "2026-12-23")
    assert (r.estado, r.rotulo) == ("vigente", "Entra en vigor el 20-02-2027")
    assert "el 23-12-2026 todavía no regía" in avisos and "ya incluye reformas" not in avisos
    r, _ = _revisar(publicados, texto, "2027-02-20")
    assert r.estado == "vigente" and not r.rotulo
    r, _ = _revisar(publicados, texto, "2026-12-01")
    assert r.estado == "no_cubierta"
