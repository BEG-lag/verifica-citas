"""Índice de artículos por fecha, construido con el historial git de leyes-mx.

leyes-mx guarda cada versión de una ley como un commit fechado (fecha de autor)
el día de su publicación en el DOF. Este módulo recorre esos commits, divide
cada versión en artículos y guarda, por ley, un JSON compacto:

    {
      "slug": "cff", "titulo": "...", "abreviatura": "CFF",
      "versiones": [{"dof": "2006-05-12", "commit": "e347..."}, ...],
      "decretos": ["1982-09-30", ...],           # fechas DOF de los decretos de reforma
      "articulos": {"17-a": {"e": "Artículo 17-A.", "t": [[0, 26, 41]]}, ...},
      "textos": ["...", ...]                     # textos distintos, sin repetir
    }

``t`` es una lista de tramos ``[primera_versión, última_versión, texto]``: el
artículo existe con ese texto de la versión ``primera`` a la ``última``
(índices de ``versiones``). Fuera de los tramos el artículo no aparece. El
mismo JSON lo leen la librería y el sitio web.
"""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import yaml

from .articulos import articulos_de_ley

FORMATO = 1


class ErrorIndice(RuntimeError):
    pass


def _git(repo: Path, *args: str, entrada: bytes | None = None) -> bytes:
    try:
        r = subprocess.run(
            ["git", "-C", str(repo), *args],
            input=entrada,
            capture_output=True,
            check=True,
            timeout=600,
        )
    except FileNotFoundError as e:  # pragma: no cover - depende del sistema
        raise ErrorIndice("Se necesita git para construir el índice.") from e
    except subprocess.CalledProcessError as e:
        raise ErrorIndice(e.stderr.decode("utf-8", "replace").strip()) from e
    return r.stdout


@dataclass
class _Version:
    commit: str
    dof: str
    blob: str


def _versiones(repo: Path, slug: str) -> list[_Version]:
    ruta = f"leyes/{slug}.md"
    salida = _git(
        repo,
        "log",
        "--no-merges",
        "--raw",
        "--no-abbrev",
        "--no-renames",
        "--date=short",
        "--format=%x1e%H%x1f%ad",
        "HEAD",
        "--",
        ruta,
    ).decode("utf-8", "replace")
    versiones: list[_Version] = []
    for registro in salida.split("\x1e"):
        registro = registro.strip()
        if not registro:
            continue
        cabeza, _, crudo = registro.partition("\n")
        commit, dof = cabeza.split("\x1f")
        blob = None
        for linea in crudo.splitlines():
            if linea.startswith(":") and linea.endswith(ruta):
                blob = linea.split()[3]
        if blob and set(blob) != {"0"}:
            versiones.append(_Version(commit=commit, dof=dof, blob=blob))
    versiones.reverse()
    # Dos commits el mismo día: manda el último.
    por_dia: dict[str, _Version] = {}
    for v in versiones:
        por_dia[v.dof] = v
    return sorted(por_dia.values(), key=lambda v: v.dof)


def _blobs(repo: Path, shas: list[str]) -> list[str]:
    entrada = ("\n".join(shas) + "\n").encode()
    crudo = _git(repo, "cat-file", "--batch", entrada=entrada)
    textos: list[str] = []
    pos = 0
    for _ in shas:
        fin = crudo.index(b"\n", pos)
        cabeza = crudo[pos:fin].split()
        tam = int(cabeza[2])
        textos.append(crudo[fin + 1 : fin + 1 + tam].decode("utf-8", "replace"))
        pos = fin + 1 + tam + 1
    return textos


def indexar_ley(repo: Path, slug: str) -> dict:
    versiones = _versiones(repo, slug)
    if not versiones:
        raise ErrorIndice(f"leyes/{slug}.md no tiene versiones en {repo}")
    contenidos = _blobs(repo, [v.blob for v in versiones])
    textos: list[str] = []
    id_texto: dict[str, int] = {}
    articulos: dict[str, dict] = {}
    front: dict = {}
    for vi, contenido in enumerate(contenidos):
        front, arts = articulos_de_ley(contenido)
        for a in arts:
            if a.texto not in id_texto:
                id_texto[a.texto] = len(textos)
                textos.append(a.texto)
            ti = id_texto[a.texto]
            entrada = articulos.setdefault(a.clave, {"e": a.etiqueta, "t": []})
            entrada["e"] = a.etiqueta
            tramos = entrada["t"]
            if tramos and tramos[-1][1] == vi - 1 and tramos[-1][2] == ti:
                tramos[-1][1] = vi
            else:
                tramos.append([vi, vi, ti])
    reformas = _reformas(repo, slug)
    return {
        "formato": FORMATO,
        "slug": slug,
        "titulo": str(front.get("title") or ""),
        "abreviatura": str(front.get("abbreviation") or slug.upper()),
        "publicada": str(front.get("published_dof") or ""),
        "ultima_reforma": str(front.get("last_reform_dof") or ""),
        "versiones": [{"dof": v.dof, "commit": v.commit} for v in versiones],
        "decretos": reformas,
        "articulos": articulos,
        "textos": textos,
    }


def _reformas(repo: Path, slug: str) -> list[str]:
    try:
        crudo = _git(repo, "show", f"HEAD:data/reformas/{slug}.json")
    except ErrorIndice:
        return []
    datos = json.loads(crudo)
    fechas = sorted({d["dof_date"] for d in datos.get("decrees", []) if d.get("dof_date")})
    return fechas


def leyes_del_catalogo(repo: Path) -> list[str]:
    datos = yaml.safe_load(_git(repo, "show", "HEAD:catalog.yml")) or {}
    return [ley["slug"] for ley in datos.get("laws", [])]


def construir(repo: Path, destino: Path, slugs: list[str] | None = None) -> dict:
    """Construye ``destino/leyes/<slug>.json`` y ``destino/catalogo.json``."""
    repo = Path(repo)
    destino = Path(destino)
    (destino / "leyes").mkdir(parents=True, exist_ok=True)
    cabeza = _git(repo, "rev-parse", "HEAD").decode().strip()
    fecha_cabeza = _git(repo, "log", "-1", "--format=%cs", "HEAD").decode().strip()
    leyes = []
    for slug in slugs or leyes_del_catalogo(repo):
        datos = indexar_ley(repo, slug)
        ruta = destino / "leyes" / f"{slug}.json"
        ruta.write_text(
            json.dumps(datos, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
        )
        ultima = datos["versiones"][-1]["dof"]
        pendientes = [d for d in datos["decretos"] if d > ultima]
        leyes.append(
            {
                "slug": slug,
                "titulo": datos["titulo"],
                "abreviatura": datos["abreviatura"],
                "versiones": len(datos["versiones"]),
                "primera": datos["versiones"][0]["dof"],
                "ultima": ultima,
                "pendientes": pendientes,
                "articulos": sum(
                    1
                    for a in datos["articulos"].values()
                    if a["t"][-1][1] == len(datos["versiones"]) - 1
                ),
                "bytes": ruta.stat().st_size,
            }
        )
    catalogo = {
        "formato": FORMATO,
        "generado": datetime.now(UTC).date().isoformat(),
        "leyes_mx": {"commit": cabeza, "fecha": fecha_cabeza},
        "leyes": leyes,
    }
    from importlib import resources

    nombres = resources.files("verifica_citas").joinpath("datos/leyes.json").read_text("utf-8")
    (destino / "nombres.json").write_text(
        json.dumps(json.loads(nombres), ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )
    from .extraer import patrones

    (destino / "patrones.json").write_text(
        json.dumps(patrones(), ensure_ascii=False, indent=1), encoding="utf-8"
    )
    (destino / "catalogo.json").write_text(
        json.dumps(catalogo, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    return catalogo
