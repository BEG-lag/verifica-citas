"""Verificación de punta a punta con un repositorio git de juguete (sin red)."""

import json
import os
import subprocess
from pathlib import Path

import pytest

from verifica_citas.extraer import extraer
from verifica_citas.indice import construir
from verifica_citas.verificar import Datos, verificar, verificar_texto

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


def _commit(repo: Path, texto: str, fecha: str) -> None:
    (repo / "leyes" / "lft.md").write_text(texto, encoding="utf-8")
    env = {
        **os.environ,
        "GIT_AUTHOR_DATE": f"{fecha}T12:00:00-06:00",
        "GIT_COMMITTER_DATE": f"{fecha}T12:00:00-06:00",
        "GIT_AUTHOR_NAME": "Diario Oficial",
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
