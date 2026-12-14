"""Utilidades de texto compartidas por el extractor, el índice y el verificador.

``doblar`` es la pieza clave: pasa a minúsculas y quita acentos *sin cambiar la
longitud* del texto, de modo que una posición en el texto doblado es la misma
posición en el original. El extractor busca sobre el texto doblado y reporta
posiciones del original. La versión en JavaScript (``docs/verifica.js``) hace
exactamente lo mismo.
"""

from __future__ import annotations

import re

_ACENTOS = str.maketrans(
    {
        "á": "a",
        "é": "e",
        "í": "i",
        "ó": "o",
        "ú": "u",
        "ü": "u",
        "à": "a",
        "è": "e",
        "ì": "i",
        "ò": "o",
        "ù": "u",
        "\u00a0": " ",
        "\u202f": " ",
        "\u2009": " ",
        "\u2011": "-",
        "\u2013": "-",
        "\u2014": "-",
        "\u2010": "-",
        "º": "o",
        "°": "o",
        "ª": "a",
    }
)

_ESPACIOS = re.compile(r"\s+")


def doblar(texto: str) -> str:
    """Minúsculas sin acentos (conserva la ñ), con la misma longitud que ``texto``."""
    salida = []
    for c in texto:
        bajo = c.lower()
        salida.append(bajo if len(bajo) == 1 else c)
    return "".join(salida).translate(_ACENTOS)


def normalizar_espacios(texto: str) -> str:
    return _ESPACIOS.sub(" ", texto).strip()


ROMANOS = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100}


def romano_a_entero(romano: str) -> int | None:
    """``viii`` -> 8. None si no es un número romano válido hasta 199."""
    r = romano.lower()
    if not r or any(c not in ROMANOS for c in r):
        return None
    total = 0
    for i, c in enumerate(r):
        valor = ROMANOS[c]
        if i + 1 < len(r) and ROMANOS[r[i + 1]] > valor:
            total -= valor
        else:
            total += valor
    if entero_a_romano(total).lower() != r:
        return None
    return total


def entero_a_romano(n: int) -> str:
    pares = [(100, "C"), (90, "XC"), (50, "L"), (40, "XL"), (10, "X"), (9, "IX")]
    pares += [(5, "V"), (4, "IV"), (1, "I")]
    salida = ""
    for valor, letra in pares:
        while n >= valor:
            salida += letra
            n -= valor
    return salida
