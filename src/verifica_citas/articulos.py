"""Artículos de una ley de leyes-mx: claves, división del archivo, fracciones e incisos.

Las convenciones de leyes-mx (ver su ``parse.py``) son estables: cada artículo
del cuerpo es un encabezado Markdown (``##### Artículo 17-A.``), las notas de la
Cámara van en cursivas (``*Párrafo reformado DOF 01-05-2019*``) y los
transitorios empiezan en un encabezado ``## TRANSITORIOS``. La lógica de
etiquetas sigue la de mcp-leyes para que una cita se resuelva igual en ambos.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace

from .texto import doblar, normalizar_espacios, romano_a_entero

# Sufijos latinos; los sinónimos que usan distintas leyes van a una sola forma.
SUFIJOS = {
    "bis": "bis",
    "ter": "ter",
    "quater": "quater",
    "quarter": "quater",
    "cuarter": "quater",
    "cuater": "quater",
    "quat": "quater",  # «83 Quat», así abrevia un decreto de la LFAFE
    "quatter": "quater",
    "cuar": "quater",  # Código Penal de Durango, 190
    "quintus": "quinquies",
    "quinquies": "quinquies",
    "quinque": "quinquies",
    "quinques": "quinquies",
    "quinter": "quinquies",  # Código Civil de Chiapas, 318
    "quin": "quinquies",
    "quitus": "quinquies",
    "sextus": "sexies",
    "sexies": "sexies",
    "sexties": "sexies",  # LGDNNA 135
    "sexis": "sexies",
    "septimus": "septies",
    "septies": "septies",
    "octavus": "octies",
    "octies": "octies",
    "nonus": "nonies",
    "nonies": "nonies",
    "novies": "nonies",
    "novenus": "nonies",
    "decimus": "decies",
    "decies": "decies",
    "undecies": "undecies",
    "undecimus": "undecies",
    "duodecies": "duodecies",
    "doudecies": "duodecies",
    "duodecimo": "duodecies",  # Código Penal de Morelos, 148
    "terdecies": "terdecies",
    "quaterdecies": "quaterdecies",
    "quindecies": "quindecies",
    "quinquiesdecies": "quindecies",
    "quinquiedecies": "quindecies",
    "sexdecies": "sexdecies",
    "sexiesdecies": "sexdecies",
    "sedecies": "sexdecies",
    "septdecies": "septdecies",
    "septiesdecies": "septdecies",
    "septiedecies": "septdecies",
    "septendecies": "septdecies",
    "octodecies": "octodecies",
    "octadecies": "octodecies",
    "novodecies": "novodecies",
    "vicies": "vicies",
    "unvicies": "unvicies",
    "duovicies": "duovicies",
    "tervicies": "tervicies",
    "quatervicies": "quatervicies",
    "quinvicies": "quinvicies",
    "sexvicies": "sexvicies",
    "septenvicies": "septvicies",
    "septvicies": "septvicies",
    "octovicies": "octovicies",
    "novovicies": "novovicies",
    "tricies": "tricies",
    "untricies": "untricies",
    "duotricies": "duotricies",
    "tertricies": "tertricies",
    "quatertricies": "quatertricies",
    "quintricies": "quintricies",
    "sextricies": "sextricies",
}
LATINOS = frozenset(SUFIJOS.values())

# «1,000»: así numera la Ordenanza General de la Armada a partir del mil.
_ETIQUETA = re.compile(
    r"^(?:art[ií]culos?|arts?)?\.?\s*(\d{1,3},\d{3}(?!\d)|\d+)(.*)$", re.IGNORECASE | re.DOTALL
)
# «58-1» (LFPCA), no «133-135» escrito como rango: el segundo número siempre es menor.
_NUMERO_GUION = re.compile(r"^-(\d{1,2})(?!\d)")
# «2.325.1»: el Código de Procedimientos Civiles mexiquense agrega un tercer número.
_PUNTO = re.compile(r"^\.(\d{1,4})(?:\.(\d{1,3}))?(?!\d)")
# «1ro.», «2do.»
_ORDINAL = re.compile(
    r"^(?:/?[oº°ª]|\s+[º°ª]|(?:er|r?o|ero|do|to|mo|vo|no)(?=\.|\s|$))(?![A-Za-zÁÉÍÓÚáéíóúÑñ])\.?"
)
# «47-AA»: la Ley de Hacienda de Yucatán sigue con dos letras después de la Z.
_DOS_LETRAS = re.compile(r"^\s?[-–]\s?([A-ZÑ]{2})(?![A-Za-zÁÉÍÓÚáéíóúÑñ])")
_RANGO = re.compile(
    r"^\s*\.?\s*(?:a|al|y)\s+(?:art[ií]culos?\s+)?(\d+)\s*(?:[oº°ª](?![A-Za-zñ]))?\.?",
    re.IGNORECASE,
)
_SEPARA = re.compile(r"[\s.,;:\-–]+")

ENCABEZADO = re.compile(r"^(#{1,6})\s+(.*?)\s*$")
ENCABEZADO_ARTICULO = re.compile(r"^art[ií]culos?\s+\d", re.IGNORECASE)
ENCABEZADO_TRANSITORIOS = re.compile(
    r"^(?:art[ií]culos?\s+)?(?:transitorios?|disposiciones\s+transitorias)\b", re.IGNORECASE
)
NOTA = re.compile(r"^\*(?!\*)(.+?)\*$")
SECCION_TRANSITORIA = re.compile(
    r"^(?:DISPOSICIONES\s+(?:TRANSITORIAS|DE\s+VIGENCIA\s+TEMPORAL)\b"
    r"|(?:ART[IÍ]CULOS\s+)?TRANSITORIOS?\s*$"
    # LIH, art. 64: «ARTÍCULO SEGUNDO. Se establecen las siguientes disposiciones transitorias…»
    r"|ART[IÍ]CULO\s+[A-ZÁÉÍÓÚ]+\.\s+Se\s+establecen\s+las\s+siguientes\s+disposiciones\s+transitorias\b)"
)
DEROGADO_DOF = re.compile(r"derogad[oa]s?\s+DOF\s+(\d{2})-(\d{2})-(\d{4})", re.IGNORECASE)


@dataclass(frozen=True)
class Etiqueta:
    numero: int
    sufijo: tuple[str, ...] = ()
    ultimo: int | None = None  # "Artículos 133 a 135."
    punto: int | None = None  # «Artículo 7.32»: libro 7, artículo 32 (Código Civil mexiquense)
    subpunto: int | None = None  # «Artículo 2.325.1»

    @property
    def cabeza(self) -> str:
        partes = (self.numero, self.punto, self.subpunto)
        return ".".join(str(n) for n in partes if n is not None)

    @property
    def clave(self) -> str:
        return "-".join([self.cabeza, *self.sufijo])

    @property
    def texto(self) -> str:
        salida = self.cabeza
        previo = salida
        for s in self.sufijo:
            if s.isalpha() and s not in LATINOS:
                # «21 Bis II», pero «29 Bis-L» y «47-AA».
                romano = previo in LATINOS and romano_a_entero(s)
                salida += (" " if romano and set(s) <= set("ivx") else "-") + s.upper()
            elif s.isdigit():
                # «58-1» y «31-A-1», pero «21 Bis 1».
                salida += (" " if previo in LATINOS else "-") + s
            else:
                salida += " " + s.capitalize()
            previo = s
        return salida


def es_romano_corto(palabra: str) -> bool:
    """``ii``, ``xiv``: sólo con I, V y X, como numeran los «Bis» que ya no alcanzan."""
    return bool(palabra) and set(palabra) <= set("ivx") and romano_a_entero(palabra) is not None


def leer_etiqueta(texto: str) -> Etiqueta | None:
    """``Artículo 3o. Bis.``, ``15-A``, ``353-Ñ``, ``29-A Bis``, ``21 bis 1``."""
    m = _ETIQUETA.match(normalizar_espacios(texto))
    if not m:
        return None
    numero = int(m[1].replace(",", ""))
    resto = m[2]
    punto = subpunto = None
    if pm := _PUNTO.match(resto):
        punto = int(pm[1])
        subpunto = int(pm[2]) if pm[2] else None
        resto = resto[pm.end() :]
    if om := _ORDINAL.match(resto):
        resto = resto[om.end() :]
    ultimo = None
    if rm := _RANGO.match(resto):
        ultimo = int(rm[1])
        resto = resto[rm.end() :]
    sufijo: list[str] = []
    if (nm := _NUMERO_GUION.match(resto)) and int(nm[1]) < numero:
        sufijo.append(nm[1])
        resto = resto[nm.end() :]
    elif (lm := _DOS_LETRAS.match(resto)) and doblar(lm[1]) not in SUFIJOS:
        sufijo.append(doblar(lm[1]))
        resto = resto[lm.end() :]
    for token in (t for t in _SEPARA.split(resto) if t):
        palabra = doblar(token)
        if palabra in SUFIJOS:
            sufijo.append(SUFIJOS[palabra])
        elif (
            (len(palabra) == 1 and palabra.isalpha())
            or (palabra == "ll" and not sufijo)  # «26-LL» (LIEPS)
            or (palabra.isdigit() and len(palabra) <= 2 and sufijo and not sufijo[-1].isdigit())
            or (sufijo and sufijo[-1] in LATINOS and es_romano_corto(palabra))  # «21 Bis II»
        ):
            sufijo.append(palabra)
        else:
            break
    return Etiqueta(
        numero=numero, sufijo=tuple(sufijo), ultimo=ultimo, punto=punto, subpunto=subpunto
    )


# «ARTICULO PRIMERO.»: así numeran su articulado unas pocas leyes (la de Neutralidad de 1939).
_PALABRAS = {
    "unic": 1, "primer": 1, "segund": 2, "tercer": 3, "cuart": 4, "quint": 5, "sext": 6, "septim": 7,
    "octav": 8, "noven": 9, "decim": 10, "undecim": 11, "duodecim": 12, "vigesim": 20, "trigesim": 30,
}  # fmt: skip
_ENCABEZADO_PALABRAS = re.compile(
    r"^art[ií]culo\s+([^\W\d]+(?:[\s-]+[^\W\d]+){0,2})\s*\.?$", re.IGNORECASE
)


def leer_etiqueta_con_palabras(texto: str) -> Etiqueta | None:
    """``ARTICULO PRIMERO.``, ``Artículo Décimo Segundo.``

    En las demás leyes un encabezado así es del decreto, no de la ley: sólo se usa cuando no
    hay ningún artículo con número.
    """
    m = _ENCABEZADO_PALABRAS.match(normalizar_espacios(texto))
    if not m:
        return None
    valores = [_PALABRAS.get(doblar(p).rstrip("oa")) for p in re.split(r"[\s-]+", m[1])]
    return None if None in valores else Etiqueta(numero=sum(v for v in valores if v))


def clave_de(texto: str) -> str | None:
    e = leer_etiqueta(texto)
    return e.clave if e else None


# ---------------------------------------------------------------- archivo de ley


def separar_front_matter(texto: str) -> tuple[dict, list[str], int]:
    import yaml

    lineas = texto.split("\n")
    if lineas and lineas[0].strip() == "---":
        for i in range(1, len(lineas)):
            if lineas[i].strip() == "---":
                try:
                    datos = yaml.safe_load("\n".join(lineas[1:i])) or {}
                except yaml.YAMLError:
                    datos = {}
                return (datos if isinstance(datos, dict) else {}), lineas, i + 1
    return {}, lineas, 0


@dataclass
class Articulo:
    clave: str
    etiqueta: str  # como aparece: "Artículo 17-A."
    texto: str  # cuerpo sin el encabezado
    # Otros textos con el mismo número: el original repite el número por error, o numera de
    # nuevo desde el 1 un título especial (la justicia de paz, en varios códigos procesales).
    repetidos: tuple[str, ...] = ()


# «lV.» por «IV.»: L minúscula tecleada como número romano en el .doc de la Cámara. leyes-mx
# la corrige en el texto vigente (misma regla que su parse.py); las versiones anteriores la
# conservan, y sin esto el artículo 539 de la LFT parecería reformado.
_ERRATA_ROMANO = re.compile(
    r"^(?=[IVXLl]*l)(?=[IVXLl]*[IVX])([IVXLl]{1,7})(?=\s*(?:\.|[-–]|\)))", re.MULTILINE
)
_ROMANO = re.compile(r"^(?:XC|XL|L?X{0,3})(?:IX|IV|V?I{0,3})$")


# Ley Aduanera y LFT: «l.», «ll.» y «lll.» por «I.», «II.» y «III.». Después de un inciso
# «k.», la «l.» sí es una letra.
_ERRATA_MINUSCULAS = re.compile(r"^l{1,3}(?=\.\s+[A-ZÁÉÍÓÚÑ])", re.MULTILINE)
_INCISO_K = re.compile(r"^k\s*[.)]", re.MULTILINE)
# Lo que leyes-mx escribe donde el .doc trae una imagen. Las versiones anteriores a esa
# marca no la tienen: no cuenta para decidir si un artículo cambió.
_MARCA_IMAGEN = re.compile(
    r"\[Imagen en el documento original:[^\]]*\]|\[imagen\]"
    # La imagen ya transcrita a mano: tampoco es una reforma que ahora se pueda leer. Si el
    # decreto cambia la tabla, la nota «Párrafo reformado DOF...» sí cambia.
    r"|<!-- imagen:[0-9a-f-]+ -->.*?<!-- /imagen -->",
    re.DOTALL,
)
_COMENTARIO_IMAGEN = re.compile(r"<!-- /?imagen(?::[0-9a-f-]+)? -->")


# Versiones anteriores traen, tras el último párrafo de algunos artículos, el encabezado de la
# división siguiente («TITULO ONCE / Autoridades del Trabajo...») o los puntos del decreto
# («ARTÍCULO SEGUNDO.- ……»). leyes-mx ya los lee como encabezados: el artículo no cambió.
_ENCABEZADO_FINAL = re.compile(
    r"\n\n(?:T[IÍ]TULO|CAP[IÍ]TULO|SECCI[OÓ]N)[ \t]+[^\n.;:]{1,40}(?:\n\n[^\n]{1,250}){0,3}\s*\Z",
    re.IGNORECASE,
)
_PUNTOS_FINALES = re.compile(
    r"(?:\n\nART[IÍ]CULOS?[ \t]+[^\n\d]{3,90}?[.…]{1,}[ \t.…]*)+\s*\Z", re.IGNORECASE
)


def _sin_encabezado_final(texto: str) -> str:
    corte = _PUNTOS_FINALES.search(texto)
    if corte and re.search(r"…|\.{4,}", corte[0]):
        texto = texto[: corte.start()]
    return _ENCABEZADO_FINAL.sub("", texto)


def para_comparar(texto: str) -> str:
    """El texto sin las marcas de imagen ni espacios de más, para saber si dos versiones dicen lo mismo."""
    return normalizar_espacios(_MARCA_IMAGEN.sub("", _sin_encabezado_final(texto)))


def sin_comentarios_de_imagen(texto: str) -> str:
    """El texto como se muestra: la transcripción se queda, sus comentarios no."""
    if "<!-- " not in texto:
        return texto
    return re.sub(r"\n{3,}", "\n\n", _COMENTARIO_IMAGEN.sub("", texto)).strip()


def corregir_romanos(texto: str) -> str:
    def corregir(m: re.Match) -> str:
        corregido = m[1].replace("l", "I")
        return corregido if _ROMANO.match(corregido) else m[1]

    texto = _ERRATA_ROMANO.sub(corregir, texto)
    if _INCISO_K.search(texto):
        return texto
    return _ERRATA_MINUSCULAS.sub(lambda m: m[0].replace("l", "I"), texto)


# «Artículo 2.48.» y, en la línea siguiente, «Sexdecies. Derogado.» (Código Administrativo
# del Estado de México): el sufijo es de la etiqueta.
_SUFIJO_ABAJO = re.compile(r"^([A-Za-zÁÉÍÓÚáéíóú]{3,15})\.(?:-)?(?=\s)")


def articulos_de_ley(texto: str) -> tuple[dict, list[Articulo]]:
    """Artículos del cuerpo de la ley (sin transitorios), en orden."""
    front, lineas, inicio = separar_front_matter(texto)
    encabezados: list[tuple[int, int, str]] = []
    for i in range(inicio, len(lineas)):
        if lineas[i].startswith("#") and (m := ENCABEZADO.match(lineas[i])):
            encabezados.append((i, len(m[1]), m[2]))
    fin_cuerpo = len(lineas)
    for i, nivel, txt in encabezados:
        if nivel >= 2 and ENCABEZADO_TRANSITORIOS.match(txt):
            fin_cuerpo = i
            break
    cuerpo = [h for h in encabezados if h[0] < fin_cuerpo]
    etiquetas = [
        leer_etiqueta(txt) if nivel >= 2 and ENCABEZADO_ARTICULO.match(txt) else None
        for _, nivel, txt in cuerpo
    ]
    if not any(etiquetas):
        etiquetas = [
            leer_etiqueta_con_palabras(txt) if nivel >= 2 else None for _, nivel, txt in cuerpo
        ]
    salida: list[Articulo] = []
    vistos: dict[str, int] = {}
    for n, ((i, _, txt), etiqueta) in enumerate(zip(cuerpo, etiquetas, strict=True)):
        if etiqueta is None:
            continue
        hasta = cuerpo[n + 1][0] if n + 1 < len(cuerpo) else fin_cuerpo
        bloque = lineas[i + 1 : hasta]
        for k, ln in enumerate(bloque):
            # Sin encabezado propio, leyes-mx deja dentro del último artículo las
            # "DISPOSICIONES TRANSITORIAS" de algunos decretos (LISR, art. 215).
            if SECCION_TRANSITORIA.match(ln.strip()):
                bloque = bloque[:k]
                break
        cuerpo_txt = corregir_romanos("\n".join(bloque).strip())
        if not etiqueta.sufijo and (sm := _SUFIJO_ABAJO.match(cuerpo_txt)):
            if (latino := SUFIJOS.get(doblar(sm[1]))) and latino != "bis":
                etiqueta = replace(etiqueta, sufijo=(latino,))
                txt = f"{txt.rstrip('. ')} {sm[1]}."
                cuerpo_txt = cuerpo_txt[sm.end() :].strip()
        claves = [etiqueta.clave]
        if etiqueta.ultimo and not etiqueta.sufijo and etiqueta.ultimo - etiqueta.numero < 50:
            # "Artículos 133 a 135. (Se derogan)": cada número del rango.
            claves = [str(k) for k in range(etiqueta.numero, etiqueta.ultimo + 1)]
        for clave in claves:
            if clave in vistos:
                previo = salida[vistos[clave]]
                if cuerpo_txt and cuerpo_txt not in (previo.texto, *previo.repetidos):
                    previo.repetidos = (*previo.repetidos, cuerpo_txt)
                continue
            vistos[clave] = len(salida)
            salida.append(Articulo(clave=clave, etiqueta=txt, texto=cuerpo_txt))
    return front, salida


def quitar_notas(texto: str) -> str:
    """Texto sin las notas editoriales en cursivas, con espacios normalizados."""
    lineas = [ln for ln in texto.splitlines() if not NOTA.match(ln.strip())]
    return normalizar_espacios(" ".join(lineas))


# «Derogado. (Decreto No. 337, P.O. No. 83, del 10 de julio de 2003)», «Se deroga»: después de la
# palabra sólo viene el decreto. «Derogado el primer párrafo» no deroga el artículo.
_DEROGADO_PARTE = re.compile(
    r"^\W*(?:se\s+)?derog\w+\W+(?:(?:el|la|los|las|su|sus)\s+)?(?:(?:primer|segund|tercer|cuart|quint|sext"
    r"|septim|octav|noven|decim|ultim|penultim)\w*\s+)?(?:parrafo|fracci|inciso|apartado|numeral|punto|base)"
)
_DEROGADO_INICIO = re.compile(r"^\(?\s*(?:se\s+deroga[n]?|derogad[oa]s?)(?![a-zñ])")
_DECRETO = re.compile(
    r"^[\s.,;:)\-]*(?:\(|\[|(?:por|segun|mediante|conforme|en|con)\s|(?:el\s+)?(?:decreto|dec\.|articulo\s+\w+\s+"
    r"(?:transitorio|del\s+decreto))|p\.?\s?o\.?|d\.?\s?o\.?|g\.?\s?[og]\.?|b\.?\s?o\.?|poe|pog|doe|dof|periodico|https?:)"
)
# Notas que el archivo trae sin cursivas: «[N. DE E. …]», «N. DE E. EN RELACIÓN CON…», «(NOTA: …)».
_EDICION = re.compile(
    r"\[N\. DE E\.[^\]]*\]|\(NOTA:[^)]*\)|^\W*N\. DE E\..*$|^> ?Nota:.*$",
    re.IGNORECASE | re.MULTILINE,
)
_VINETA = re.compile(r"^[·•\\*\s]+")
_TITULO = re.compile(
    r"(?:De|Del|Disposiciones|Inmatriculaci[oó]n|Cap[ií]tulo|T[ií]tulo|Secci[oó]n)\b[^.]{0,90}",
    re.IGNORECASE,
)
_REPUBLICADA = re.compile(r"^\s*\((?:REPUBLICADA|F\. DE E)[^)]*\)", re.IGNORECASE)
_NOTA_DEROGADO = re.compile(r"\barticulos?\b(?:(?!\bparrafo|\bfracci|\binciso).)*\bderogad[oa]s?\b")


def esta_derogado(texto: str) -> bool:
    """``Se deroga.``, ``(Derogada)``, ``Derogado. (Decreto No. 337, P.O. No. 83…)``."""
    t = doblar(quitar_notas(texto)).strip()
    # «XIII.- (Se deroga)»: el rótulo de la fracción puede llevar punto y guion.
    t = re.sub(r"^(?:[a-z]{1,6}[.)]|[ivxlc]+\.)\s*(?:[-–]\s*)?", "", t) if len(t) < 80 else t
    if len(t) < 60 and t.lstrip("(").startswith(("se deroga", "derogad")):
        return True
    if not t.strip(" .…-"):
        # Sólo quedan notas: «*Artículo reformado POG 05-07-1997 y derogado 01-06-2016*».
        notas = [doblar(ln) for ln in texto.splitlines() if NOTA.match(ln.strip())]
        return bool(notas) and bool(_NOTA_DEROGADO.search(notas[-1]))
    original = _VINETA.sub("", normalizar_espacios(quitar_notas(_EDICION.sub(" ", texto))))
    t = doblar(original)
    m = _DEROGADO_INICIO.match(t)
    if not m or _DEROGADO_PARTE.match(t):
        return False
    resto = t[m.end() :]
    if t.startswith("("):
        # «(DEROGADO, P.O. 29 DE DICIEMBRE DE 2000) CAPÍTULO IV…»: lo que sigue es un título, no
        # una oración. Con una oración después, no se sabe si el artículo está vivo.
        cierre = resto.find(")")
        sigue = _REPUBLICADA.sub("", original[m.end() + cierre + 1 :]).strip(" .")
        titulo = (
            sigue == sigue.upper()
            or bool(_TITULO.fullmatch(sigue))
            or not original.rstrip().endswith((".", ";", ":"))
        )
        return 0 <= cierre < 300 and len(sigue) < 300 and titulo
    return len(resto) < 300 and bool(_DECRETO.match(resto))


def derogado_dof(texto: str) -> str | None:
    """Fecha del decreto que derogó, según la nota de la Cámara («Derogado DOF 01-05-2019»)."""
    fechas = [f"{m[3]}-{m[2]}-{m[1]}" for m in DEROGADO_DOF.finditer(texto)]
    return max(fechas) if fechas else None


# ---------------------------------------------------------- fracciones e incisos

_FRACCION = re.compile(
    r"^([IVXLC]+)(\s+(?:[Bb]is|BIS|[Tt]er|TER|[Qq]u[aá]ter|QU[AÁ]TER))?\s*\.(?:-)?\s*(.*)$"
)
_INCISO = re.compile(r"^(?:[IVXLC]+\.\s+)?([a-zñ])[.)](?:\.?-)?\s+(.*)$")
_INCISO_MAYUSCULA = re.compile(r"^(?:[IVXLC]+\.\s+)?([A-ZÑ])\)(?:\.?-)?\s+(.*)$")
_APARTADO = re.compile(r"^([A-Z])[.)]\s+(.*)$")


def apartado(texto: str, letra: str) -> str | None:
    """Segmento del apartado ``letra`` (``A.``, ``B.``) del artículo, o None."""
    letra = letra.upper()
    lineas = texto.splitlines()
    inicio = None
    for i, ln in enumerate(lineas):
        m = _APARTADO.match(ln.strip())
        if not m:
            continue
        if inicio is None and m[1] == letra:
            inicio = i
        elif inicio is not None and m[1] == chr(ord(letra) + 1):
            return "\n".join(lineas[inicio:i])
    return "\n".join(lineas[inicio:]) if inicio is not None else None


def fracciones(texto: str) -> dict[str, str]:
    """Fracciones del texto, en orden: ``{"i": "...", "ii": "...", "xv-bis": "..."}``.

    Se recorren en secuencia (I, II, III...) para no confundir un apartado ``C.``
    o una línea suelta con una fracción. Se tolera un salto de un número, porque
    el texto oficial a veces trae erratas (el art. 123, apartado B, tiene una
    fracción «XI (sic 05-12-1960).» donde va la IX).
    """
    salida: dict[str, list[str]] = {}
    esperado = 1
    actual: str | None = None
    for ln in texto.splitlines():
        m = _FRACCION.match(ln.strip())
        if m:
            valor = romano_a_entero(m[1])
            if valor is not None and esperado <= valor <= esperado + 1 and not m[2]:
                actual = m[1].lower()
                salida[actual] = [ln]
                esperado = valor + 1
                continue
            if valor == esperado - 1 and m[2] and actual:
                actual = f"{m[1].lower()}-{doblar(m[2].strip())}"
                salida[actual] = [ln]
                continue
        if actual is not None:
            salida[actual].append(ln)
    return {k: "\n".join(v).strip() for k, v in salida.items()}


_LETRAS = "abcdefghijklmnñopqrstuvwxyz"


def incisos(texto: str) -> dict[str, str]:
    """Incisos ``a)``, ``b)``... de la primera lista del texto, o ``A)``, ``B)``... (LIEPS 2)."""
    return _incisos(texto, _INCISO) or _incisos(texto, _INCISO_MAYUSCULA)


def _incisos(texto: str, patron: re.Pattern) -> dict[str, str]:
    salida: dict[str, list[str]] = {}
    actual: str | None = None
    for ln in texto.splitlines():
        m = patron.match(ln.strip())
        if m:
            letra = m[1].lower()
            pos = _LETRAS.index(letra)
            previo = _LETRAS.index(actual) if actual else -1
            if pos == previo + 1 or (pos == previo + 2 and _LETRAS[previo + 1] == "ñ"):
                actual = letra
                salida[actual] = [ln]
                continue
            if letra == "a" and actual:
                break  # empieza otra lista de incisos
        if actual is not None:
            salida[actual].append(ln)
    return {k: "\n".join(v).strip() for k, v in salida.items()}
