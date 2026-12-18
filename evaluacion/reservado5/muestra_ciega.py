"""Saca la quinta muestra reservada (reservado5) según PROTOCOLO.md: las 282 leyes nuevas.

    uv run python evaluacion/reservado5/muestra_ciega.py --leyes-mx ../leyes-mx

No importa nada de verifica-citas: el filtro de candidatas es propio, para que la
muestra no dependa del código que se mide.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import subprocess
import unicodedata
from pathlib import Path

COMMIT_LEYES = "f3172421c5d81c1a797a5754640a03912ac3c2b0"
SEMILLA = 2026121805
TAMANO = 150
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


def apartada(oracion: str) -> bool:
    """Mitad que no se miró al corregir: huella sha256 con primer byte impar."""
    return hashlib.sha256(oracion.encode()).digest()[0] % 2 == 1


def candidata(oracion: str) -> bool:
    f = doblar(oracion)
    return bool(ANCLA.search(f) or CONSTITUCIONAL.search(f))


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--leyes-mx", default=str(RAIZ.parent / "leyes-mx"))
    args = p.parse_args()
    repo = Path(args.leyes_mx)
    prueba = json.loads((RAIZ / "evaluacion/casos.json").read_text())
    usadas = {c["texto"] for c in prueba["casos"]}
    r4 = json.loads((RAIZ / "evaluacion/reservado4/muestra.json").read_text())
    usadas |= {f["texto"] for f in r4["frases"]}
    corpus36 = set(prueba["corpus"])
    candidatas: list[tuple[str, int, str]] = []
    for ruta in archivos(repo):
        slug = Path(ruta).stem
        if slug in corpus36:
            continue
        for i, o in enumerate(oraciones(leer(repo, ruta))):
            if candidata(o) and apartada(o) and o not in usadas:
                candidatas.append((slug, i, o))
    azar = random.Random(SEMILLA)
    candidatas.sort(key=lambda x: (x[0], x[1]))
    frases = [
        {"id": f"res5-{k:03d}", "ley": slug, "texto": o}
        for k, (slug, _i, o) in enumerate(azar.sample(candidatas, TAMANO), 1)
    ]
    datos = {
        "commit_leyes_mx": COMMIT_LEYES,
        "semilla": SEMILLA,
        "candidatas": len(candidatas),
        "frases": frases,
    }
    destino = AQUI / "muestra.json"
    destino.write_text(json.dumps(datos, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{datos['candidatas']} candidatas; {len(frases)} frases -> {destino}")


if __name__ == "__main__":
    main()
