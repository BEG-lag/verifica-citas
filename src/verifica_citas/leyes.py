"""Catálogo de nombres y abreviaturas de leyes (``datos/leyes.json``)."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from functools import cache
from importlib import resources

from .texto import doblar


@dataclass(frozen=True)
class Ley:
    """Una ley reconocida. ``slug`` es None si no está en el corpus de leyes-mx."""

    nombre: str  # nombre oficial (el primero del catálogo)
    slug: str | None = None
    nota: str | None = None  # para leyes fuera del corpus: abrogada, local, ambigua...
    antes: str | None = None  # para leyes del corpus: qué hubo antes de su primera versión
    vigor_desde: str | None = None  # si abrogó a una ley homónima: su entrada en vigor
    decimales: bool = False  # numera «7.32»: sólo en estas leyes se lee así
    avisos_abreviatura: dict[str, str] = field(default_factory=dict, compare=False, hash=False)

    @property
    def en_corpus(self) -> bool:
        return self.slug is not None


@dataclass
class Catalogo:
    nombres: list[tuple[str, Ley]]  # (nombre doblado, ley), del más largo al más corto
    abreviaturas: dict[str, Ley]
    por_slug: dict[str, Ley]

    def por_nombre(self, doblado: str, pos: int) -> tuple[Ley, int] | None:
        """La ley cuyo nombre empieza en ``doblado[pos:]`` (el más largo gana)."""
        for nombre, ley in self.nombres:
            if doblado.startswith(nombre, pos):
                fin = pos + len(nombre)
                if fin >= len(doblado) or not _es_letra(doblado[fin]):
                    return ley, fin
        return None

    def patron_nombres(self) -> re.Pattern:
        if not hasattr(self, "_patron_nombres"):
            alternativas = "|".join(re.escape(n) for n, _ in self.nombres)
            self._patron_nombres = re.compile(rf"(?<![a-zñ0-9])(?:{alternativas})(?![a-zñ0-9])")
        return self._patron_nombres

    def patron_abreviaturas(self) -> re.Pattern:
        if not hasattr(self, "_patron_abrev"):
            largas = sorted((a for a in self.abreviaturas if len(a) >= 3), key=len, reverse=True)
            alternativas = "|".join(re.escape(a) for a in largas)
            self._patron_abrev = re.compile(
                rf"(?<![A-Za-zÁÉÍÓÚÑáéíóúñ0-9])(?:{alternativas})(?![A-Za-zÁÉÍÓÚÑáéíóúñ0-9])"
            )
        return self._patron_abrev

    def por_abreviatura(self, original: str, pos: int) -> tuple[Ley, int, str] | None:
        m = _TOKEN_ABREV.match(original, pos)
        if not m:
            return None
        token = m[0]
        # Probar el token completo y luego sin el punto final ("CFF." al final de frase).
        for candidato in (token, token.rstrip(".")):
            if candidato in self.abreviaturas:
                return self.abreviaturas[candidato], pos + len(candidato), candidato
        return None


_TOKEN_ABREV = re.compile(r"[A-Z][A-Za-z]*(?:\.[A-Z][A-Za-z]*)*\.?(?![A-Za-zÁÉÍÓÚÑáéíóúñ0-9])")


def _es_letra(c: str) -> bool:
    return c.isalpha() or c.isdigit()


@cache
def catalogo() -> Catalogo:
    crudo = json.loads(
        resources.files("verifica_citas").joinpath("datos/leyes.json").read_text("utf-8")
    )
    return catalogo_de(crudo)


def catalogo_de(crudo: dict) -> Catalogo:
    nombres: list[tuple[str, Ley]] = []
    abreviaturas: dict[str, Ley] = {}
    por_slug: dict[str, Ley] = {}
    for slug, info in crudo["corpus"].items():
        ley = Ley(
            nombre=info["nombres"][0],
            slug=slug,
            antes=info.get("antes"),
            vigor_desde=info.get("vigor_desde"),
            decimales=info.get("decimales", False),
            avisos_abreviatura=info.get("aviso_abreviatura", {}),
        )
        por_slug[slug] = ley
        nombres += [(doblar(n), ley) for n in info["nombres"]]
        abreviaturas.update({a: ley for a in info["abreviaturas"]})
    for info in crudo["fuera"]:
        ley = Ley(nombre=info["nombres"][0], nota=info.get("nota"))
        nombres += [(doblar(n), ley) for n in info["nombres"]]
        abreviaturas.update({a: ley for a in info["abreviaturas"]})
    nombres.sort(key=lambda par: -len(par[0]))
    return Catalogo(nombres=nombres, abreviaturas=abreviaturas, por_slug=por_slug)
