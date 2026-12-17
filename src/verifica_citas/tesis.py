"""Citas de tesis y jurisprudencia del Semanario Judicial de la Federación (fase 1).

Reconoce la clave de control y el registro digital de una tesis, y los empareja
cuando van juntos:

    2a./J. 58/2010                       jurisprudencia de la Segunda Sala
    1a. CCLXXIV/2016 (10a.)              tesis aislada de la Primera Sala
    P./J. 11/2021 (11a.)                 jurisprudencia del Pleno
    I.4o.C.3 K (11a.)                    tesis aislada de un tribunal colegiado
    XVI.1o.A. J/12 (10a.)                jurisprudencia de un tribunal colegiado
    PC.I.A. J/123 A (10a.)               jurisprudencia de un pleno de circuito
    Registro digital: 2023456            registro digital del SJF

Con el registro digital genera el enlace a la ficha del SJF. En esta fase sólo se
revisa el formato: que el registro tenga de 5 a 7 dígitos, que el texto no llame
jurisprudencia a una tesis aislada (o al revés) y que el año sea posible. **No**
comprueba que la tesis exista ni que diga lo que se le atribuye: eso requiere el
acervo de tesis, que todavía no está en leyes-mx.

``docs/verifica.js`` implementa las mismas reglas (``extraerTesis``) con las mismas
expresiones regulares, que se publican en ``docs/data/patrones.json``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from itertools import pairwise

from .texto import doblar

URL_SJF = "https://sjf2.scjn.gob.mx/detalle/tesis/{registro}"

ESTADOS_TESIS = {
    "enlazada": "Con registro digital",
    "sin_registro": "Sin registro digital",
    "registro_invalido": "Registro no válido",
}

# Claves de la Suprema Corte: P./J. 11/2021, 2a./J. 58/2010, 1a. CCLXXIV/2016 (10a.)
TESIS_SCJN = re.compile(
    r"(?<![A-Za-z0-9_.])(?P<org>P|1a|2a)\.\s?"
    r"(?:/\s?J\.\s?(?P<jnum>\d{1,4})\s?/\s?(?P<janio>\d{4}|\d{2})"
    r"|(?P<rom>[IVXLCDM]{1,10})\s?/\s?(?P<ranio>\d{4}|\d{2}))(?!\d)"
    r"(?:\s?\((?P<epoca>\d{1,2})a\.\))?"
)
# Claves de tribunales colegiados, plenos de circuito y plenos regionales. Sin la
# época entre paréntesis sólo se aceptan si llevan «J/» (jurisprudencia), para no
# confundirlas con numeraciones romanas del propio escrito.
TESIS_TCC = re.compile(
    r"(?<![A-Za-z0-9_.])(?P<org>(?:PC|PR)\.(?:[A-Z]{1,3}\.){1,4}"
    r"|\([IVX]{1,4}\s+Regi[oó]n\)\s?\d{1,2}o\.(?:[A-Z]{1,3}\.){0,3}"
    r"|[IVXL]{1,6}\.\d{1,2}o\.(?:[A-Z]{1,3}\.){0,3})"
    r"\s?(?:(?P<j>J/)\s?)?(?P<num>\d{1,4})(?!\d)"
    r"(?:\s?(?P<mat>[A-Z]{1,2})(?![A-Za-z]))?"
    r"(?:\s?\((?P<epoca>\d{1,2})a\.\))?"
)
# Registro digital, sobre el texto doblado: «Registro digital: 2023456»,
# «No. Registro: 168,124», «registro 164618».
TESIS_REGISTRO = re.compile(
    r"(?<![a-zñ])(?:(?:numero|num\.|no\.)\s+(?:de\s+)?)?(?:registro|reg\.)(?P<dig>\s+digital)?"
    r"\s*(?:numero|num\.|no\.)?\s*:?\s*(?P<num>\d{1,3}(?:[.,]\d{3})+(?!\d)|\d+)(?!\d)"
)
# Palabras que confirman que un registro suelto es de una tesis.
TESIS_CONTEXTO = re.compile(
    r"(?<![a-zñ])(?:tesis|jurisprudencias?|semanario|sjf|rubro|epoca)(?![a-zñ])"
)
# Cómo llama el texto a la tesis justo antes de la clave.
TESIS_TIPO = re.compile(
    r"(?<![a-zñ])(?:(?P<j>jurisprudencias?)|(?P<a>tesis\s+aisladas?|criterios?\s+aislados?)|tesis)(?![a-zñ])"
)

DISTANCIA_CLAVE_REGISTRO = 1500  # la clave va antes del registro (cita con transcripción)
DISTANCIA_REGISTRO_CLAVE = 400  # el registro va antes de la clave (ficha copiada del SJF)
CONTEXTO_ANTES = 300
CONTEXTO_DESPUES = 150
VENTANA_TIPO = 80

_ORGANOS_SCJN = {
    "P": "Pleno de la SCJN",
    "1a": "Primera Sala de la SCJN",
    "2a": "Segunda Sala de la SCJN",
}


@dataclass
class CitaTesis:
    """Una tesis citada. ``inicio`` y ``fin`` marcan la clave (o el registro, si va solo)."""

    inicio: int
    fin: int
    texto: str
    clave: str | None = None
    organo: str | None = None
    tipo: str | None = None  # "jurisprudencia" o "aislada"
    epoca: int | None = None
    anio: int | None = None
    registro: str | None = None
    inicio_registro: int | None = None
    fin_registro: int | None = None
    estado: str = "sin_registro"
    motivo: str = ""
    avisos: list[str] = field(default_factory=list)
    url: str | None = None

    def describir(self) -> str:
        if self.clave and self.registro:
            return f"{self.clave} · registro {self.registro}"
        if self.clave:
            return self.clave
        return f"Registro digital {self.registro}"

    def como_dict(self) -> dict:
        return {
            "clave": self.clave,
            "organo": self.organo,
            "tipo": self.tipo,
            "epoca": self.epoca,
            "anio": self.anio,
            "registro": self.registro,
            "estado": self.estado,
            "etiqueta_estado": ESTADOS_TESIS[self.estado],
            "motivo": self.motivo,
            "avisos": self.avisos,
            "url": self.url,
            "inicio": self.inicio,
            "fin": self.fin,
            "texto": self.texto,
        }


def _normal(texto: str) -> str:
    """Iguala «4º.» con «4o.» y «1ª.» con «1a.» sin cambiar la longitud."""
    return texto.translate(
        str.maketrans({"º": "o", "°": "o", "ª": "a", " ": " ", " ": " ", " ": " "})
    )


def _anio(texto: str) -> int:
    n = int(texto)
    if len(texto) == 2:
        return 1900 + n  # las claves con dos dígitos son de la Novena Época o anteriores
    return n


def _claves(n: str) -> list[CitaTesis]:
    vistas: list[CitaTesis] = []
    for m in TESIS_SCJN.finditer(n):
        jur = m.group("jnum") is not None
        vistas.append(
            CitaTesis(
                inicio=m.start(),
                fin=m.end(),
                texto="",
                clave=m.group(0),
                organo=_ORGANOS_SCJN[m.group("org")],
                tipo="jurisprudencia" if jur else "aislada",
                epoca=int(m.group("epoca")) if m.group("epoca") else None,
                anio=_anio(m.group("janio") if jur else m.group("ranio")),
            )
        )
    for m in TESIS_TCC.finditer(n):
        if not m.group("j") and not m.group("epoca"):
            continue
        org = m.group("org")
        if org.startswith("PC."):
            organo = "Pleno de Circuito"
        elif org.startswith("PR."):
            organo = "Pleno Regional"
        elif org.startswith("("):
            organo = "Tribunal Colegiado auxiliar"
        else:
            organo = "Tribunal Colegiado de Circuito"
        vistas.append(
            CitaTesis(
                inicio=m.start(),
                fin=m.end(),
                texto="",
                clave=m.group(0),
                organo=organo,
                tipo="jurisprudencia" if m.group("j") else "aislada",
                epoca=int(m.group("epoca")) if m.group("epoca") else None,
            )
        )
    vistas.sort(key=lambda c: (c.inicio, -c.fin))
    salida: list[CitaTesis] = []
    for c in vistas:
        if salida and c.inicio < salida[-1].fin:
            continue
        salida.append(c)
    return salida


def _registros(f: str) -> list[tuple[int, int, str, bool]]:
    """(inicio, fin, dígitos, dice «digital») de cada registro en el texto doblado."""
    return [
        (m.start(), m.end(), re.sub(r"[.,]", "", m.group("num")), m.group("dig") is not None)
        for m in TESIS_REGISTRO.finditer(f)
    ]


def _con_contexto(f: str, inicio: int, fin: int) -> bool:
    antes = f[max(0, inicio - CONTEXTO_ANTES) : inicio]
    despues = f[fin : fin + CONTEXTO_DESPUES]
    return bool(TESIS_CONTEXTO.search(antes) or TESIS_CONTEXTO.search(despues))


def _emparejar(
    claves: list[CitaTesis], registros: list[tuple[int, int, str, bool]]
) -> dict[int, int]:
    """Empareja claves y registros vecinos (sin otra clave ni registro entre ellos).

    Devuelve {índice de clave: índice de registro}. Se toman primero los pares más cercanos.
    """
    items = [(c.inicio, c.fin, "c", i) for i, c in enumerate(claves)]
    items += [(r[0], r[1], "r", i) for i, r in enumerate(registros)]
    items.sort(key=lambda x: (x[0], x[2]))
    pares = []
    for a, b in pairwise(items):
        if a[2] == b[2]:
            continue
        hueco = b[0] - a[1]
        limite = DISTANCIA_CLAVE_REGISTRO if a[2] == "c" else DISTANCIA_REGISTRO_CLAVE
        if 0 <= hueco <= limite:
            pares.append((hueco, a, b))
    usados: set[tuple[str, int]] = set()
    salida: dict[int, int] = {}
    for _hueco, a, b in sorted(pares, key=lambda p: (p[0], p[1][0])):
        if (a[2], a[3]) in usados or (b[2], b[3]) in usados:
            continue
        usados |= {(a[2], a[3]), (b[2], b[3])}
        c, r = (a, b) if a[2] == "c" else (b, a)
        salida[c[3]] = r[3]
    return salida


def _revisar(c: CitaTesis, f: str) -> None:
    if c.registro is None:
        c.estado = "sin_registro"
        c.motivo = (
            "Sin registro digital: agrégalo para que la tesis se pueda abrir directo en el SJF."
        )
    elif not 5 <= len(c.registro) <= 7:
        c.estado = "registro_invalido"
        c.motivo = (
            f"El registro digital {c.registro} no tiene el formato del SJF (de 5 a 7 dígitos)."
        )
    else:
        c.estado = "enlazada"
        c.url = URL_SJF.format(registro=c.registro)
        c.motivo = (
            f"Registro digital {c.registro}: abre la ficha en el SJF y confirma que la tesis "
            "existe y dice lo que se cita."
        )
    if c.clave is not None:
        inicio_parrafo = f.rfind("\n", 0, c.inicio) + 1
        ventana = f[max(inicio_parrafo, c.inicio - VENTANA_TIPO) : c.inicio]
        ultimo = None
        for m in TESIS_TIPO.finditer(ventana):
            ultimo = m
        if ultimo is not None:
            if ultimo.group("j") and c.tipo == "aislada":
                c.avisos.append(
                    f"La clave {c.clave} es de tesis aislada (no lleva «J»), pero el texto la "
                    "llama jurisprudencia."
                )
            elif ultimo.group("a") and c.tipo == "jurisprudencia":
                c.avisos.append(
                    f"La clave {c.clave} es de jurisprudencia (lleva «J»), pero el texto la llama "
                    "tesis aislada."
                )
        if c.anio is not None and not 1917 <= c.anio <= date.today().year:
            c.avisos.append(f"El año de la clave ({c.anio}) no es posible.")


def extraer_tesis(texto: str) -> list[CitaTesis]:
    """Las tesis citadas en ``texto``, en orden de aparición."""
    n = _normal(texto)
    f = doblar(texto)
    claves = _claves(n)
    registros = _registros(f)
    pares = _emparejar(claves, registros)
    usados = set(pares.values())
    citas: list[CitaTesis] = []
    for i, c in enumerate(claves):
        if i in pares:
            r = registros[pares[i]]
            c.registro, c.inicio_registro, c.fin_registro = r[2], r[0], r[1]
        citas.append(c)
    for j, (ini, fin, num, digital) in enumerate(registros):
        if j in usados or not (digital or _con_contexto(f, ini, fin)):
            continue
        citas.append(
            CitaTesis(
                inicio=ini, fin=fin, texto="", registro=num, inicio_registro=ini, fin_registro=fin
            )
        )
    citas.sort(key=lambda c: c.inicio)
    for c in citas:
        c.texto = texto[c.inicio : c.fin]
        if c.clave is not None:
            c.clave = texto[c.inicio : c.fin]
        _revisar(c, f)
    return citas


def patrones_tesis() -> dict[str, str]:
    """Las expresiones regulares de este módulo, para ``docs/verifica.js``."""
    nombres = ["TESIS_SCJN", "TESIS_TCC", "TESIS_REGISTRO", "TESIS_CONTEXTO", "TESIS_TIPO"]
    return {n: globals()[n].pattern.replace("(?P<", "(?<") for n in nombres}


def constantes_tesis() -> dict[str, int]:
    return {
        "distancia_clave_registro": DISTANCIA_CLAVE_REGISTRO,
        "distancia_registro_clave": DISTANCIA_REGISTRO_CLAVE,
        "contexto_antes": CONTEXTO_ANTES,
        "contexto_despues": CONTEXTO_DESPUES,
        "ventana_tipo": VENTANA_TIPO,
    }
