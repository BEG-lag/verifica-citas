"""Catálogo de nombres y abreviaturas de leyes (``datos/leyes.json``)."""

from __future__ import annotations

import json
import re
from collections.abc import Iterator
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
    ambigua: bool = False  # varias leyes se llaman así: ``nota`` dice cuáles
    estatal: bool = False
    decimales: bool = False  # numera «7.32»: sólo en estas leyes se lee así
    avisos_abreviatura: dict[str, str] = field(default_factory=dict, compare=False, hash=False)

    @property
    def en_corpus(self) -> bool:
        return self.slug is not None


# Palabras que no distinguen una ley de otra: «Ley de los Residuos Sólidos» y «Ley de Residuos
# Sólidos». «Municipios» sí distingue, salvo al final.
VACIAS = frozenset(
    [
        "a",
        "al",
        "con",
        "de",
        "del",
        "e",
        "el",
        "en",
        "estado",
        "la",
        "las",
        "libre",
        "lo",
        "los",
        "o",
        "para",
        "por",
        "que",
        "soberano",
        "su",
        "sus",
        "u",
        "y",
    ]
)
# Tampoco distinguen «y sus Municipios» ni «Ley Número 129».
SOBRA = re.compile(
    r"\s+y\s+(?:(?:de\s+)?(?:sus|los)\s+)?municipios(?![a-zñ])|,?\s+(?:numero|num\.)\s+\d+(?!\d)"
)
_PALABRA = re.compile(r"[a-zñ0-9]+")


def clave_palabras(nombre: str) -> str:
    """Las palabras con contenido del nombre, en orden alfabético y sin repetir."""
    palabras = _PALABRA.findall(SOBRA.sub("", doblar(nombre)))
    return " ".join(sorted({p for p in palabras if p not in VACIAS}))


@dataclass
class Catalogo:
    nombres: list[tuple[str, Ley]]  # (nombre doblado, ley), del más largo al más corto
    abreviaturas: dict[str, Ley]
    por_slug: dict[str, Ley]

    def __post_init__(self) -> None:
        # Con miles de leyes no se puede probar nombre por nombre ni compilar una sola
        # expresión: se buscan recortes del texto de cada largo posible, del mayor al menor.
        self._por_texto: dict[str, Ley] = {}
        for nombre, ley in self.nombres:
            self._por_texto.setdefault(nombre, ley)
        self._largos = sorted({len(n) for n in self._por_texto}, reverse=True)
        inicios = sorted({n.split(" ", 1)[0] for n in self._por_texto}, key=lambda p: (-len(p), p))
        self._inicio = re.compile(
            rf"(?<![a-zñ0-9])(?:{'|'.join(map(re.escape, inicios))})(?![a-zñ0-9])"
        )

    def por_palabras(self, escrito: str) -> Ley | None:
        """La única ley cuyo nombre tiene las mismas palabras con contenido, en cualquier orden."""
        if not hasattr(self, "_por_palabras"):
            self._por_palabras: dict[str, Ley | None] = {}
            for nombre, ley in self.nombres:
                clave = clave_palabras(nombre)
                previa = self._por_palabras.setdefault(clave, ley)
                if previa is not None and (previa is not ley or not ley.slug):
                    self._por_palabras[clave] = None  # dos leyes: no se adivina
        clave = clave_palabras(escrito)
        return self._por_palabras.get(clave) if clave.count(" ") >= 2 else None

    def por_nombre(self, doblado: str, pos: int) -> tuple[Ley, int] | None:
        """La ley cuyo nombre empieza en ``doblado[pos:]`` (el más largo gana)."""
        if not self._inicio.match(doblado, pos):
            return None
        for largo in self._largos:
            fin = pos + largo
            if fin > len(doblado) or (fin < len(doblado) and _es_letra(doblado[fin])):
                continue
            if ley := self._por_texto.get(doblado[pos:fin]):
                return ley, fin
        return None

    def menciones(self, doblado: str) -> Iterator[tuple[int, int, Ley]]:
        """Todos los nombres de ley del texto, sin traslaparse: (inicio, fin, ley)."""
        pos = 0
        while m := self._inicio.search(doblado, pos):
            encontrada = self.por_nombre(doblado, m.start())
            if encontrada:
                yield m.start(), encontrada[1], encontrada[0]
            pos = encontrada[1] if encontrada else m.end()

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
        for candidato in (token, token.rstrip("."), token.replace(".", "")):
            if candidato in self.abreviaturas:
                largo = len(token) if "." in token.rstrip(".") else len(candidato)
                return self.abreviaturas[candidato], pos + largo, candidato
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
            nombre=info.get("titulo") or info["nombres"][0],
            slug=slug,
            antes=info.get("antes"),
            vigor_desde=info.get("vigor_desde"),
            estatal=info.get("estatal", False),
            decimales=info.get("decimales", False),
            avisos_abreviatura=info.get("aviso_abreviatura", {}),
        )
        por_slug[slug] = ley
        nombres += [(doblar(n), ley) for n in info["nombres"]]
        abreviaturas.update({a: ley for a in info["abreviaturas"]})
    for info in crudo["fuera"]:
        ley = Ley(
            nombre=info["nombres"][0], nota=info.get("nota"), ambigua=info.get("ambigua", False)
        )
        nombres += [(doblar(n), ley) for n in info["nombres"]]
        abreviaturas.update({a: ley for a in info["abreviaturas"]})
    nombres.sort(key=lambda par: -len(par[0]))
    return Catalogo(nombres=nombres, abreviaturas=abreviaturas, por_slug=por_slug)
