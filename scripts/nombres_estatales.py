"""Nombres con que se citan los ordenamientos estatales.

Un código se cita como «Código Civil del Estado de Jalisco», «para el Estado de Jalisco» o «de
Jalisco», y el título oficial sólo usa una de esas formas. Aquí se generan las demás. Nunca se
agrega el nombre sin el estado: «Código Civil» a secas no dice de cuál se trata.
"""

from __future__ import annotations

import re

OFICIALES = {
    "Coahuila": "Coahuila de Zaragoza",
    "Michoacán": "Michoacán de Ocampo",
    "Veracruz": "Veracruz de Ignacio de la Llave",
}
CDMX = (
    "para el Distrito Federal",
    "del Distrito Federal",
    "para la Ciudad de México",
    "de la Ciudad de México",
    "de la CDMX",
    "para la CDMX",
)


def colas(estado: str) -> list[str]:
    if estado == "Ciudad de México":
        return list(CDMX)
    if estado == "Estado de México":
        return [
            "del Estado de México",
            "para el Estado de México",
            "del Estado Libre y Soberano de México",
        ]
    salida = []
    for nombre in dict.fromkeys([OFICIALES.get(estado, estado), estado]):
        salida += [
            f"del Estado de {nombre}",
            f"para el Estado de {nombre}",
            f"del Estado Libre y Soberano de {nombre}",
            f"para el Estado Libre y Soberano de {nombre}",
            f"de {nombre}",
            f"para {nombre}",
        ]
    return salida


def base(titulo: str, estado: str) -> str:
    """El título sin el estado: «Código Penal para el Estado de Baja California» -> «Código Penal»."""
    nombres = sorted(
        {estado, OFICIALES.get(estado, estado), "México", "Distrito Federal"}, key=len, reverse=True
    )
    donde = "|".join(
        re.escape(n) for n in nombres if n != "México" or estado in ("Estado de México",)
    )
    cola = re.compile(
        r",?\s+(?:del?|para(?: el| la)?|en(?: el| la)?)\s+(?:la\s+)?(?:Estado\s+)?(?:Libre\s+y\s+Soberano\s+)?(?:de\s+)?"
        rf"(?:{donde})\s*$",
        re.IGNORECASE,
    )
    titulo = re.sub(r",?\s+N[úu]mero\s+\d+\s*$", "", titulo.strip(" ."))
    titulo = re.sub(r"\s+y\s+(?:sus\s+)?municipios$", "", titulo, flags=re.IGNORECASE)
    titulo = re.sub(
        r"(?:\s+del\s+Estado)?,\s+(?:Michoac[aá]n|Nuevo Le[oó]n|Sonora|Veracruz)$", "", titulo
    )
    return cola.sub("", titulo).strip(" ,")


def variantes(titulo: str, estado: str) -> list[str]:
    titulo = titulo.strip(" .")
    b = base(titulo, estado)
    bases = [b]
    if b.startswith("Constitución Política"):
        bases.append("Constitución")
    salida = [titulo] if b != titulo else []  # «Código de Procedimientos Civiles», sin estado
    for x in bases:
        salida += [f"{x} {c}" for c in colas(estado)]
    return list(dict.fromkeys(salida))
