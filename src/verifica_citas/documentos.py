"""Lectura de documentos: .txt, .md y .docx (sin dependencias externas).

Del .docx se toma el cuerpo y, al final, las notas al pie y al final, porque
ahí suelen ir las citas en escritos y dictámenes.
"""

from __future__ import annotations

import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def _texto_xml(xml: bytes) -> str:
    raiz = ElementTree.fromstring(xml)
    parrafos: list[str] = []
    for p in raiz.iter(f"{W}p"):
        partes: list[str] = []
        for nodo in p.iter():
            if nodo.tag == f"{W}t" and nodo.text:
                partes.append(nodo.text)
            elif nodo.tag == f"{W}tab":
                partes.append("\t")
            elif nodo.tag in (f"{W}br", f"{W}cr"):
                partes.append("\n")
            elif nodo.tag == f"{W}noBreakHyphen":
                partes.append("-")
        parrafos.append("".join(partes))
    return "\n".join(parrafos)


def leer_docx(ruta: Path | str) -> str:
    with zipfile.ZipFile(ruta) as z:
        nombres = set(z.namelist())
        texto = _texto_xml(z.read("word/document.xml"))
        for extra, titulo in (
            ("word/footnotes.xml", "Notas al pie"),
            ("word/endnotes.xml", "Notas"),
        ):
            if extra in nombres:
                notas = _texto_xml(z.read(extra)).strip()
                if notas:
                    texto += f"\n\n[{titulo}]\n{notas}"
    return texto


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
