"""Saca la tercera muestra reservada (reservado3) según PROTOCOLO.md.

    uv run python evaluacion/reservado3/muestra_ciega.py --leyes-mx ../leyes-mx

No importa nada de verifica-citas: el filtro de candidatas es propio, para que la
muestra no dependa del código que se mide.
"""

from __future__ import annotations

import argparse
import json
import random
import re
import subprocess
import unicodedata
from pathlib import Path

COMMIT_LEYES = "f85ed2dfbdea6b7f34d8e930aa55f97f36e6efab"
SEMILLA = 20261217
TAMANO = 75
AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]

ANCLA = re.compile(r"(?<![a-z])(?:articulos?|arts?\.|preceptos?|numerales?)[^0-9]{0,3}\d")
CONSTITUCIONAL = re.compile(r"\d+\s*(?:o\.?)?\s+constitucional(?:es)?(?![a-z])")
PARTE = re.compile(r"(?<=\.)\s+(?=[A-ZÁÉÍÓÚÑ])")


def doblar(texto: str) -> str:
    sin = unicodedata.normalize("NFD", texto.lower())
    return "".join(c for c in sin if unicodedata.category(c) != "Mn")


def archivos(repo: Path) -> list[str]:
    salida = subprocess.run(
        ["git", "-C", str(repo), "ls-tree", "--name-only", COMMIT_LEYES, "leyes/"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.split()
    return sorted(a for a in salida if a.endswith(".md") and not a.endswith(".reformas.md"))


def leer(repo: Path, ruta: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), "show", f"{COMMIT_LEYES}:{ruta}"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout


def oraciones(texto: str) -> list[str]:
    if texto.startswith("---"):
        texto = texto.split("\n---", 1)[1] if "\n---" in texto else texto
    salida = []
    for linea in texto.splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#") or (linea.startswith("*") and linea.endswith("*")):
            continue
        for o in PARTE.split(linea):
            o = o.strip()
            if 40 <= len(o) <= 700:
                salida.append(o)
    return salida


def candidata(oracion: str) -> bool:
    f = doblar(oracion)
    return bool(ANCLA.search(f) or CONSTITUCIONAL.search(f))


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--leyes-mx", default=str(RAIZ.parent / "leyes-mx"))
    args = p.parse_args()
    repo = Path(args.leyes_mx)
    usadas = {c["texto"] for c in json.loads((RAIZ / "evaluacion/casos.json").read_text())["casos"]}
    candidatas = []
    for ruta in archivos(repo):
        slug = Path(ruta).stem
        for i, o in enumerate(oraciones(leer(repo, ruta))):
            if candidata(o) and o not in usadas:
                candidatas.append((slug, i, o))
    candidatas.sort(key=lambda x: (x[0], x[1]))
    elegidas = random.Random(SEMILLA).sample(candidatas, TAMANO)
    muestra = [
        {"id": f"res3-{k:02d}", "ley": slug, "texto": o}
        for k, (slug, _i, o) in enumerate(elegidas, 1)
    ]
    destino = AQUI / "muestra.json"
    destino.write_text(
        json.dumps(
            {
                "commit_leyes_mx": COMMIT_LEYES,
                "semilla": SEMILLA,
                "candidatas": len(candidatas),
                "frases": muestra,
            },
            ensure_ascii=False,
            indent=1,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"{len(candidatas)} candidatas; {len(muestra)} frases -> {destino}")


if __name__ == "__main__":
    main()
