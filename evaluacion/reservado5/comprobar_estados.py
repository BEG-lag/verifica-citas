"""Pone, sin el código de verifica-citas, el estado de cada cita anotada en reservado5.

    uv run python evaluacion/reservado5/comprobar_estados.py --leyes-mx ../leyes-mx

Lee cada ley de leyes-mx en el commit fijado con ``git show``, localiza el
encabezado del artículo en el cuerpo (antes de los transitorios) y la fracción con
expresiones regulares propias, y deriva el estado: vigente, derogado o no_existe.
Lee ``acordadas.json`` (ley, artículo y fracción) y escribe ``anotaciones.json`` con el
estado. Imprime las que salen derogadas o inexistentes, para releerlas a mano. No
importa nada de verifica-citas.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import unicodedata
from functools import cache
from pathlib import Path

COMMIT_LEYES = "f3172421c5d81c1a797a5754640a03912ac3c2b0"
AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
ENCABEZADO = re.compile(r"^#{1,6}\s+(.*)$")
TRANSITORIOS = re.compile(r"^#{1,6}\s+(?:art[ií]culos?\s+)?transitorios?\b", re.IGNORECASE)
# «(Se deroga).» o «Derogado.»; la segunda forma se agregó después de la medición ciega.
DEROGA = re.compile(r"^\(?\s*(?:se\s+deroga|derogad[oa])", re.IGNORECASE)
# Sufijos latinos que las leyes usan indistintamente; misma convención que casos.json.
SINONIMOS = {
    "quat": "quater",
    "quintus": "quinquies",
    "sextus": "sexies",
    "sexties": "sexies",
    "septimus": "septies",
    "octavus": "octies",
    "nonus": "nonies",
    "novies": "nonies",
    "decimus": "decies",
}
REPO = Path()


def doblar(texto: str) -> str:
    """Minúsculas sin acentos; conserva la ñ (en «353-Ñ» distingue artículos)."""
    sin = unicodedata.normalize("NFD", texto.lower().replace("ñ", "\0"))
    return "".join(c for c in sin if unicodedata.category(c) != "Mn").replace("\0", "ñ")


def clave(encabezado: str) -> str | None:
    """«Artículo 17-H Bis.» -> «17-h-bis»; «Artículo 4o.-A.» -> «4-a»."""
    f = doblar(encabezado).strip()
    m = re.match(r"^articulo\s+(\d{1,3},\d{3}|\d+)\s*(?:/?[oº°]\.?(?![a-z]))?(.*)$", f)
    if not m:
        return None
    resto = re.sub(r"[^a-z0-9ñ]+", " ", m.group(2)).split()
    resto = [SINONIMOS.get(r, r) for r in resto]
    return "-".join([m.group(1).replace(",", ""), *resto])


@cache
def articulos(slug: str) -> dict[str, list[str]] | None:
    try:
        texto = subprocess.run(
            ["git", "-C", str(REPO), "show", f"{COMMIT_LEYES}:leyes/{slug}.md"],
            check=True,
            capture_output=True,
            text=True,
        ).stdout
    except subprocess.CalledProcessError:
        return None
    salida: dict[str, list[str]] = {}
    actual = None
    for linea in texto.splitlines():
        if TRANSITORIOS.match(linea):
            break
        m = ENCABEZADO.match(linea)
        if m:
            actual = clave(m.group(1))
            if actual is not None:
                salida.setdefault(actual, [])
            continue
        if actual is not None and linea.strip():
            salida[actual].append(linea.strip())
    return salida


def estado(slug: str, articulo: str, fraccion: str | None) -> str:
    arts = articulos(slug)
    if arts is None:
        return "no_cubierta"
    cuerpo = arts.get(articulo)
    if cuerpo is None:
        return "no_existe"
    texto = [ln for ln in cuerpo if not (ln.startswith("*") and ln.endswith("*"))]
    if texto and all(DEROGA.match(ln) for ln in texto[:1]) and len(texto) == 1:
        return "derogado"
    if fraccion is None:
        return "vigente"
    patron = re.compile(rf"^{re.escape(fraccion)}\s*[.\-–)]", re.IGNORECASE)
    for ln in texto:
        if patron.match(ln):
            resto = patron.sub("", ln, count=1).strip(" .-–")
            return "derogado" if DEROGA.match(resto) else "vigente"
    return "no_existe"


def main() -> None:
    global REPO
    p = argparse.ArgumentParser()
    p.add_argument("--leyes-mx", default=str(RAIZ.parent / "leyes-mx"))
    REPO = Path(p.parse_args().leyes_mx)
    acordadas = json.loads((AQUI / "acordadas.json").read_text("utf-8"))
    a_mano = {
        (c["id"], c["articulo"], c["fraccion"]): c["estado"]
        for c in json.loads((AQUI / "estados_a_mano.json").read_text("utf-8"))["citas"]
    }
    salida: dict[str, list[dict]] = {}
    for id_, citas in acordadas.items():
        salida[id_] = []
        for c in citas:
            if c["ley"] is None:
                salida[id_].append(c)
                continue
            derivado = estado(c["ley"], c["articulo"], c["fraccion"])
            final = a_mano.get((id_, c["articulo"], c["fraccion"]), derivado)
            if derivado != "vigente" or final != derivado:
                print(
                    f"{id_}: {c['ley']} {c['articulo']} {c['fraccion'] or ''}: {derivado} -> {final}"
                )
            salida[id_].append({**c, "estado": final})
    (AQUI / "anotaciones.json").write_text(
        json.dumps(salida, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    print(f"{len(salida)} frases, {sum(map(len, salida.values()))} citas")


if __name__ == "__main__":
    main()
