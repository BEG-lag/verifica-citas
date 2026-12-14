"""Lectura de documentos: .txt, .md y .docx (sin dependencias externas).

Del .docx se toma el cuerpo y, al final, las notas al pie y al final, porque
ahí suelen ir las citas en escritos y dictámenes.
"""

from __future__ import annotations

import re
from pathlib import Path

from .docx import leer_docx


def leer(ruta: Path | str) -> str:
    ruta = Path(ruta)
    if ruta.suffix.lower() == ".docx":
        return leer_docx(ruta)
    crudo = ruta.read_bytes()
    try:
        return crudo.decode("utf-8-sig")
    except UnicodeDecodeError:
        return crudo.decode("cp1252")


def linea_columna(texto: str, pos: int) -> tuple[int, int]:
    linea = texto.count("\n", 0, pos) + 1
    inicio = texto.rfind("\n", 0, pos) + 1
    return linea, pos - inicio + 1


_ESPACIOS = re.compile(r"\s+")
