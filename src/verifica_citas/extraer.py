"""Detección de citas legales en texto libre.

Reconoce, entre otras, estas formas:

    art. 17-A del CFF
    artículos 14 y 16 constitucionales
    el 27 constitucional
    fracción VIII del art. 14 de la LFDA
    artículo 123, apartado A, fracción IV, de la Constitución
    artículos 1o. a 5o. de la LGSM
    artículos 5 de la LFT y 14 del CFF
    artículo 42 del mismo ordenamiento

La búsqueda corre sobre el texto *doblado* (minúsculas, sin acentos, misma
longitud; ver ``texto.doblar``) y las abreviaturas se comparan sobre el texto
original, porque ahí sí importan las mayúsculas. Cada cita sale con su
posición en el texto original.

``docs/verifica.js`` implementa las mismas reglas para el sitio web; las
pruebas corren el mismo conjunto de casos contra las dos implementaciones.
"""

from __future__ import annotations

import re
import unicodedata
from calendar import monthrange
from dataclasses import dataclass, field

from .articulos import SUFIJOS, Etiqueta, es_romano_corto
from .leyes import Catalogo, Ley, catalogo
from .texto import doblar, entero_a_romano, romano_a_entero

_SUF = "|".join(sorted(SUFIJOS, key=lambda s: (-len(s), s)))

ANCLA = re.compile(
    r"(?<![a-zñ])(?:articulos?|arts?\.?|numeral(?:es)?|diversos?|preceptos?)\s*(?=\d)"
)
# «el numeral 47 de la LFT» y «el diverso 27 de la LOPSRM» son artículos; «el numeral 9 del
# artículo 15» y «diversos 20 trabajadores», no: sólo valen si dicen de qué ley son.
ANCLA_NUMERAL = re.compile(r"(?<![a-zñ])(?:numeral|diversos?)\s*$")
ANCLA_SINGULAR = re.compile(r"(?<![a-zñ])(?:articulo|art\.?|precepto|numeral|diverso)\s*$")


def _patron_etiqueta(numero_guion: str, numero: str = r"\d{1,4}") -> re.Pattern:
    return re.compile(
        rf"({numero})(?![\d])(?![.,]\d)((?:\.?o|er|ro|ero|do|to|mo|vo|no)\.?(?![a-zñ]))?"
        + numero_guion
        # «47-AA»: dos letras sólo con el guion pegado.
        + r"(?:(?:\s?-\s?(?=(?:ll|[a-zñ])(?![a-zñ0-9]))|-(?=[a-zñ]{2}(?![a-zñ0-9])))"
        r"(ll|[a-zñ]{1,2})(?![a-zñ0-9])(?:-(\d{1,2})(?!\d))?)?"
        # «17 Bis», «17-Bis», «21 Bis 1», «21 Bis II», «29 Bis-L», «77 Bis 35-K».
        rf"((?:(?:\s+|\s?-\s?)(?:{_SUF})(?:\s?-?\s?\d{{1,2}}(?!\d)(?:-[a-zñ](?![a-zñ0-9)]))?|[\s-][ivx]{{1,5}}(?![a-zñ0-9)])"
        r"|-[a-zñ](?![a-zñ0-9)]))?(?![a-zñ]))*)(?!\s*%|[a-zñ/])\.?"
    )


# «58-1» es un artículo de la LFPCA; «14-16» es un rango escrito con guion. El segundo
# número de una etiqueta siempre es menor: si no lo es, se lee sin él (ETIQUETA_SIN_GUION).
ETIQUETA = _patron_etiqueta(r"(?:-(\d{1,2})(?!\d))?")
ETIQUETA_SIN_GUION = _patron_etiqueta(r"(?:-(\d{1,2})(?!\d)(?!))?")
# «artículo 7.32 del Código Civil del Estado de México». En cualquier otra ley un número así no
# es un artículo («8.1 de la Convención Americana», «1.5%»): ver _leer_grupo.
ETIQUETA_PUNTO = _patron_etiqueta(r"(?:-(\d{1,2})(?!\d)(?!))?", r"\d{1,4}(?:\.\d{1,4}){0,2}")
# «2448 D» y «29 Bis A»: la letra separada por un espacio, como la escribe el Código Civil de la
# Ciudad de México. Se busca en el original, porque sólo vale en mayúscula, y en el texto
# doblado el espacio se cambia por un guion. No entran I, V ni X (fracciones), ni una abreviatura
# («27 C. Civil»), ni «ARTÍCULOS 14 Y 16» o «ARTÍCULO 5 A 10».
LETRA_SUELTA = re.compile(
    r"(?<![\d.,])(\d{1,4}(?:\.\d{1,4})?(?:[oº°]\.?)?(?:[ \u00a0](?:[Bb][Ii][Ss]|[Tt][Ee][Rr]))?)"
    r"[ \u00a0](?:[B-DF-HJ-NÑP-TWZ](?![\wÁÉÍÓÚÑáéíóúñ)º°]|\.\s?[A-ZÁÉÍÓÚÑ])"
    r"|[AEOUY](?=[,;.]?(?:\s+[a-zñ]|\s*$)|[,;]))"
)
# «artículos 2,554 y 2,587 del Código Civil», como los escriben los notarios.
_CIENTOS = "cien|ciento|doscientos|trescientos|cuatrocientos|quinientos|seiscientos|setecientos|ochocientos|novecientos"
_ORDINAL = {
    p: i
    for i, p in enumerate(
        [
            "primero",
            "segundo",
            "tercero",
            "cuarto",
            "quinto",
            "sexto",
            "septimo",
            "octavo",
            "noveno",
            "decimo",
        ],
        1,
    )
}
_PALABRA_NUM = (
    rf"(?:{_CIENTOS}|mil|un|uno|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece|catorce|quince"
    r"|dieciseis|diecisiete|dieciocho|diecinueve|veinte|veintiun|veintiuno|veintidos|veintitres|veinticuatro|veinticinco"
    r"|veintiseis|veintisiete|veintiocho|veintinueve|treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa"
    + "".join(f"|{p}" for p in _ORDINAL)
    + r")(?![a-zñ])"
)
# «artículo dos mil quinientos cincuenta y cuatro», «artículo noveno», «fracción diecinueve».
CON_PALABRAS = re.compile(
    r"(?<![a-zñ])((?:articulos?|fraccion)\s+)("
    + _PALABRA_NUM
    + r"(?:\s+(?:y\s+)?"
    + _PALABRA_NUM
    + r")*)"
)
ANCLA_PALABRAS = re.compile(r"(?<![a-zñ])articulos?\s+\d+\s{2,}")
MILES = re.compile(r"(?<=[\s(])([1-3]),(\d{3})(?![\d,]|\.\d)")
# «artículo 9o. (noveno)»: la repetición con letra no dice nada nuevo.
CON_LETRA = re.compile(
    r"(?<=\d)(?:o\.?|°)?\s*(\((?:primer|segund|tercer|cuart|quint|sext|septim|octav|noven|decim|vigesim|trigesim"
    r"|cuadragesim|quincuagesim|centesim|un[oa]|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece"
    r"|catorce|quince|dieci|veint|treint|cuarent|cincuent|sesent|setent|ochent|novent|cien|dosc|tresc|cuatroc"
    r"|quinient|seisc|setec|ochoc|novec|mil)[a-zñ ]{0,60}\))"
)
RANGO = re.compile(r"\s+(?:a|al)\s+(?=\d)")
SEPARADOR = re.compile(
    r"\s*[,;]\s*(?:y\s+|e\s+)?(?:(?:el|los|del|al)\s+)?(?:(?:articulos?|arts?\.?|numerales?)\s*)?(?=\d)"
    # «61, fracción XXIII, en relación con el 107, ambos de la Ley de Amparo».
    r"|\s*,?\s*en\s+(?:relacion|correlacion|concordancia)\s+con\s+(?:el|los)\s+(?:(?:diversos?|articulos?|numeral(?:es)?|preceptos?)\s+)?(?=\d)"
    # «47 o 48 de la LFT», pero no «5 o 10 días».
    r"|\s+(?:o|u|y/o)\s+(?=\d{1,4}(?:o\.?|-[a-z])?(?:\s+(?:bis|ter|quater))?(?:\s*[,;.)]|\s+(?:de\s+la|del|constitucional)(?![a-zñ])))"
    r"|\s*,?\s+(?:y|e)\s*,?\s+(?:(?:el|los|del|al)\s+)?(?:(?:articulos?|arts?\.?|numerales?)\s*)?(?=\d)"
)
CONTINUA = re.compile(
    r"\s*[,;]?\s*(?:y|e|asi\s+como|o|(?:y\s+)?en\s+(?:relacion|correlacion|concordancia)\s+con)?\s*"
    r"(?:(?:el|los|del|al|en\s+el|en\s+los)\s+)?"
    r"(?:(?:articulos?|arts?\.?|numeral(?:es)?|diversos?)\s*)?(?=\d)"
)

_ORDINALES = (
    "primer|primero|segundo|tercer|tercero|cuarto|quinto|sexto|septimo|octavo|noveno|decimo"
    "|ultimo|penultimo"
)
_ORD_PARRAFO = rf"(?:{_ORDINALES}|final|\d+)"
_ORD_FRACCION = (
    "primera|segunda|tercera|cuarta|quinta|sexta|septima|octava|novena|decima"
    "|undecima|duodecima|decimoprimera|decimosegunda|decimotercera|decimocuarta|decimoquinta"
)
_SUF_FRACCION = r"(?:\s+(?:bis|ter|quater|quinquies|sexies|septies|octies|nonies)(?:\s+\d(?!\d))?|-[a-zñ](?![a-zñ0-9]))"
_ROMANO = rf"(?:[ivxlc]+{_SUF_FRACCION}?|{_ORD_FRACCION})"
_LISTA_ROMANOS = (
    rf"{_ROMANO}(?:\s*(?:,\s*(?:y|e|o)(?![a-zñ])|,|y|e|o|a\s+la|a|al)\s*{_ROMANO}(?![a-zñ]))*"
)
_PARRAFO = (
    rf"(?:(?:{_ORDINALES})a?(?:\s*(?:,|y|e)\s*(?:{_ORDINALES})a?)*\s+parrafos?"
    rf"|(?:con\s+(?:un|el|los)\s+)?parrafos?\s+{_ORD_PARRAFO}"
    rf"(?:\s*(?:,|y|e|a)\s*(?:{_ORDINALES}|final)(?![a-zñ]))*)"
)
# «primer párrafo», «y el último párrafo», «con un tercer párrafo»; con «y» sólo si el
# párrafo no es de otro artículo («y el segundo párrafo del artículo 10»).
DET_PARRAFO = re.compile(
    rf"\s*,?\s*(?:con\s+(?:un|el|los)\s+)?{_PARRAFO}(?![a-zñ])"
    rf"|\s*,?\s*(?:y|e)\s+(?:con\s+)?(?:(?:un|el|los)\s+)?{_PARRAFO}(?![a-zñ])"
    r"(?!\s*,?\s*(?:del?|al?|en|de\s+los|a\s+los)\s+(?:(?:el|la|los|las)\s+)?"
    r"(?:articulos?|arts?\.|fracci|frs?\.|incisos?|apartado))"
)
DET_APARTADO = re.compile(r"\s*,?\s*apartado\s+([a-z])\)?(?![a-zñ])")
DET_FRACCION = re.compile(
    r"\s*,?\s*(?:con\s+(?:(?:las?|una)\s+)?)?(?:fracci(?:on|ones)|fracc?s?\.|fracc(?=\s)|frs?\.|bases?)\s*:?\s*("
    + _LISTA_ROMANOS
    + r")(?![a-zñ])"
)
DET_INCISO = re.compile(
    r"\s*,?\s*(?:con\s+(?:(?:el|un|los)\s+)?)?incisos?\s+([a-z])\)?(?![a-zñ])"
    r"(?:\s*(?:,\s*(?:y|e|o)?|y|e|o|a|al)\s*[a-z]\))*"
)
# «106 con un inciso c) a la fracción XVII»: sólo después de un inciso o un párrafo.
DET_DE_FRACCION = re.compile(
    r"\s*,?\s*(?:de|a)\s+las?\s+(?:fracci(?:on|ones)|fracc?\.|frs?\.)\s*("
    + _LISTA_ROMANOS
    + r")(?![a-zñ])"
)
# «artículo 15, numeral 9»: el numeral es una parte del artículo, no otro artículo.
DET_NUMERAL = re.compile(
    r"\s*,?\s*(?:numeral\s+\d{1,2}(?!\d)"
    r"|numerales\s+\d{1,2}(?:\s*,\s*\d{1,2})*\s*,?\s*(?:y|e|a|al)\s+\d{1,2}(?!\d))"
)
# «fracciones II, inciso a), y VII, inciso b)»: la lista de fracciones sigue tras el detalle.
# Sólo números con I, V o X, y nunca «c)», que es un inciso.
DET_MAS_FRACCIONES = re.compile(
    r"\s*(?:,\s*(?:(?:y|e|o)\s+)?|(?:y|e|o)\s+)"
    r"([ivx]+(?:\s+(?:bis|ter|quater))?(?:\s*(?:,\s*(?:y|e|o)(?![a-zñ])|,|y|e|o|a)\s*[ivx]+(?:\s+(?:bis|ter|quater))?(?![a-zñ)]))*)"
    r"(?![a-zñ)])"
)
DEMAS = re.compile(
    r"\s*,?\s+(?:y|e)\s+(?:demas|otros|los\s+demas)\s+(?:aplicables|relativos|conducentes|correlativos)"
    r"|\s*,?\s+y\s+(?:relativos|correlativos|siguientes)(?![a-zñ])"
)

# Entre la fracción y el artículo: «del», «al», «previstas en el», «a que se refiere el».
_ENLACE = (
    r"(?:todas\s+)?"
    r"(?:(?:(?:previst|establecid|contenid|senalad|contemplad|indicad|enunciad|referid|mencionad"
    r"|descrit|enumerad|listad|comprendid|consignad|dispuest)[ao]s?\s+(?:en|por)"
    r"|(?:a|en)\s+(?:que|las?\s+que)\s+(?:se\s+refieren?|aluden?|hacen?\s+referencia))\s+(?:el|los)"
    r"|del|al|de\s+los|a\s+los|de\s+el|de\s+la|de)"
    r"(?:\s+(?:citad|mencionad|referid|aludid|propi|mism|present)[oe]s?)?\s*"
)

PREVIO = re.compile(
    r"(?<![a-zñ])(?:(?:el|la|los|las)\s+)?"
    rf"(?:(?P<par>{_PARRAFO})\s*,?\s*(?:de\s+la\s+|del\s+)?)?"
    r"(?:incisos?\s+(?P<inc>[a-z])\)?\s*,?\s*(?:(?:de|a)\s+la\s+)?)?"
    r"(?:(?:fracci(?:on|ones)|fracc?\.|frs?\.|bases?)\s*"
    r"(?P<fr>" + _LISTA_ROMANOS + r")\s*,?\s*"
    rf"(?:(?:de\s+la\s+)?base\s+(?:{_ORD_FRACCION})\s*,?\s*)?"
    r"(?:del\s+apartado\s+(?P<ap1>[a-z])\)?\s*,?\s*)?"
    rf"(?:del?\s+{_PARRAFO}\s*,?\s*)?)?"
    r"(?:o\s+apartado\s+[a-z]\)?\s*,?\s*)?"
    r"(?:apartado\s+(?P<ap2>[a-z])\)?\s*,?\s*)?" + _ENLACE + r"$"
)
# Lo que va antes de otra unidad del mismo artículo: «la fracción I y [en la fracción V del
# artículo 82]», «la fracción IV y se deroga [la fracción VII del artículo 5]». Se aplica
# hacia atrás, una unidad a la vez, sobre el texto que termina donde empieza la siguiente.
PREVIO_LISTA = re.compile(
    r"(?<![a-zñ])(?:(?:el|la|los|las|un|una|unas)\s+)?"
    rf"(?:{_PARRAFO}\s*,?\s*(?:de\s+la\s+|a\s+la\s+))?"
    r"(?:incisos?\s+(?P<inc>[a-z])\)?\s*,?\s*(?:(?:de|a)\s+la\s+)?)?"
    r"(?:fracci(?:on|ones)|fracc?\.|frs?\.)\s*"
    r"(?P<fr>" + _LISTA_ROMANOS + r")(?![a-zñ])"
    r"(?:\s*,?\s*del\s+apartado\s+(?P<ap>[a-z])\)?)?"
    r"\s*(?:,\s*(?:(?:y|e|o|asi\s+como)\s+)?|(?:y|e|o|asi\s+como)\s+)"
    r"(?:se\s+(?:reforman?|adicionan?|derogan?|modifican?)\s+)?"
    r"(?:(?:en|de|por|con|a)\s+)?(?:(?:un|una|unas)\s+)?$"
)

LEY_CONSTITUCIONAL = re.compile(r"\s*,?\s*constitucional(?:es)?(?![a-zñ])")
LEY_DE = re.compile(
    r"\s*,?\s*(?:(?:ambos|ambas|todos|todas)(?:\s+ell[oa]s)?\s+)?"
    r"(?:de\s+la|del|de\s+los|de\s+las|de\s+el|de|a\s+la|al)\s+"
)
# «de la vigente Ley Federal del Trabajo»
LEY_CALIFICADA = re.compile(
    r"(?:vigente|actual|multicitad[ao]|supracitad[ao]|nuev[ao])\s+(?=ley|codigo|constitucion|reglamento)"
)
# «de la anterior Ley de Amparo», «la abrogada Ley del Seguro Social»
LEY_VIEJA = re.compile(
    r"(?:anterior|antigu[ao]|abrogad[ao]|derogad[ao]|extint[ao])\s+(?=ley|codigo|constitucion|reglamento)"
)
# «artículo 89, LGSM», «art. 87 LFT»: sin «de la» sólo valen las abreviaturas y los nombres exactos.
LEY_PEGADA = re.compile(r"\s*,?\s+\(?|\s*,\s*|\s*\(")
LEY_ESTA = re.compile(
    r"(?:esta|la\s+presente|el\s+presente|este|presente)\s+"
    r"(?:ley|codigo|constitucion|ordenamiento|decreto|reglamento)(?![a-zñ])"
)
LEY_ANTERIOR = re.compile(
    r"(?:(?:mism[ao]|citad[ao]|propi[ao]|referid[ao]|aludid[ao]|invocad[ao]|precitad[ao]"
    r"|mencionad[ao]|senalad[ao]|indicad[ao]|dich[ao]|es[ea]|aquell?[ao]?)\s+"
    r"(?:ley|codigo|ordenamiento|constitucion|cuerpo\s+(?:normativo|legal|de\s+leyes)|norma|legislacion)"
    r"|(?:ley|codigo|ordenamiento)(?:\s+(?:legal|adjetivo|sustantivo))?\s+(?:en\s+(?:cita|consulta|comento)|citad[ao]|invocad[ao]|mencionad[ao]"
    r"|referid[ao]|de\s+la\s+materia))(?![a-zñ])"
)
# «Ley de Ingresos del Municipio de Guadalajara, para el ejercicio fiscal 2019»
OTRO_ANIO = re.compile(
    r"\s*,?\s*(?:para|correspondiente|por|del|en)\s[^.;\n]{0,30}?ejercicio(?:\s+fiscal)?[^.;\n\d]{0,20}(20\d\d)(?!\d)"
)
# «Ley de Amparo de 1936»: el año dice de cuál de las leyes con ese nombre se trata.
ANIO_LEY = re.compile(r"\s*,?\s*(?:de|del(?:\s+ano)?(?:\s+de)?)\s+((?:18|19|20)\d\d)(?!\d)")
# Lo que, pegado al nombre de una ley federal, dice que es la de un estado o la de otro país.
AJENA = re.compile(
    r"\s+(?:politica\s+)?(?:local|estatal|particular|municipal)(?![a-zñ])"
    r"|\s+(?:del|de\s+este|de\s+nuestro|de\s+dicho|en\s+el|para\s+el|en\s+este)\s+(?:propio\s+)?estado(?!\s+mexicano)(?![a-zñ])"
    r"|\s+de\s+los\s+estados\s+unidos\s+de\s+(?:norte)?america"
    r"|\s+(?:[a-zñ]{3,}(?:ense|eca|teca|ana)|yucateca|nayarita|potosina|oaxaquena|tabasquena|hidrocalida|neoleonesa"
    r"|nuevoleonesa|chiapaneca|jarocha|espanola|argentina|chilena|francesa|italiana|alemana)(?![a-zñ])"
)
NO_AJENA = re.compile(
    r"\s+(?:mexicana|humana|ciudadana|urbana|aduana|semana|republicana)(?![a-zñ])"
)
VIGENTE_EN = re.compile(r"\s+vigente\s+(?=en\s|para\s)", re.IGNORECASE)
LEY_SOLA = re.compile(r"(?:ley|codigo)(?![a-zñ])")
LOCAL = re.compile(
    r"\s*,?\s+(?:del\s+estado|en\s+el\s+estado|de\s+la\s+ciudad\s+de\s+mexico|para\s+el\s+estado|para\s+la\s+ciudad"
    r"|del\s+distrito\s+federal|para\s+el\s+distrito\s+federal|de\s+la\s+cdmx|para\s+la\s+cdmx"
    r"|(?:de|para|en)\s+(?:aguascalientes|baja\s+california|campeche|chiapas|chihuahua|coahuila|colima"
    r"|durango|guanajuato|guerrero|hidalgo|jalisco|michoacan|morelos|nayarit|nuevo\s+leon|oaxaca"
    r"|puebla|queretaro|quintana\s+roo|san\s+luis\s+potosi|sinaloa|sonora|tabasco|tamaulipas"
    r"|tlaxcala|veracruz|yucatan|zacatecas)(?![a-zñ]))"
)
# El nombre hasta la primera entidad que menciona, aunque lleve minúsculas, comas o número.
HASTA_ENTIDAD = re.compile(
    r"(?:ley|codigo|constitucion|reglamento|estatuto)(?![a-zñ])[^;:\n]{3,260}?(?<![a-zñ])"
    r"(?:aguascalientes|baja\s+california(?:\s+sur)?|campeche|chiapas|chihuahua|ciudad\s+de\s+mexico"
    r"|cdmx|distrito\s+federal|coahuila|colima|durango|estado\s+de\s+mexico|guanajuato|guerrero"
    r"|hidalgo|jalisco|michoacan|morelos|nayarit|nuevo\s+leon|oaxaca|puebla|queretaro"
    r"|quintana\s+roo|san\s+luis\s+potosi|sinaloa|sonora|tabasco|tamaulipas|tlaxcala|veracruz"
    r"|yucatan|zacatecas)(?![a-zñ])"
)
NOMBRE_GENERICO = re.compile(
    r"(?P<cab>Ley|LEY|Código|Codigo|CÓDIGO|Reglamento|REGLAMENTO|Constitución|Norma|NOM)"
    r"(?P<resto>(?:,?\s+(?:[A-ZÁÉÍÓÚÑ][\wÁÉÍÓÚÑáéíóúñ-]*|de|del|la|las|los|el|y|e|en|para|sobre"
    r"|al|a|por|contra|con)(?![\wÁÉÍÓÚÑáéíóúñ])"
    # «Tenencia o Uso de Vehículos», pero no «Ley X o Ley Y»
    r"|,?\s+[ou](?=\s+(?!Ley|LEY|C[óo]digo|C[ÓO]DIGO|Reglamento|Constituci[óo]n)[A-ZÁÉÍÓÚÑ]))*)"
)
ABREV_DESCONOCIDA = re.compile(r"[LCR][A-Z][A-Za-z]{0,8}(?![A-Za-zÁÉÍÓÚÑáéíóúñ0-9])")
# El nombre continúa: «… para el Desarrollo», «… Burocrático». No «… en Vigor», «… Vigente»,
# «… de los Estados Unidos Mexicanos», «… Reglamentaria del…» ni «… del Título Tercero».
SIGUE_NOMBRE = re.compile(
    r"\s+(?:(?:de|del|de\s+la|de\s+las|de\s+los|para|para\s+el|para\s+la|en\s+materia\s+de|sobre|contra)\s+)?"
    r"(?!(?:Vig|Vigente|Vigor|Reglament|Federal|Mexican|México|Estados|Rep[úu]blica|Uni[óo]n|Naci[óo]n|T[íi]tulo|Cap[íi]tulo"
    r"|Libro|Secci[óo]n|Art|Fracc|Ley|C[óo]digo|Constituci|Poder|Congreso|Juez|Juzgad|Tribunal|Sala|Suprema|Pleno"
    r"|Decreto|Diario|DOF|Lic|Cd|Ciudad|Secretar|Instituto|Artículo|Nuev|Publicad|Texto|Cláusula|Anexo|Contrato)[a-záéíóúñ]*)"
    r"[A-ZÁÉÍÓÚÑ][a-záéíóúñ]{3,}"
)
EN_LISTA = re.compile(
    r"\s*[,:]?\s*(?:en\s+sus?\s+)?(?:articulos?|arts?\.?|numeral(?:es)?|preceptos?)\s*\d"
)
NO_ES_LEY = re.compile(
    r"\s*,?\s*(?:de\s+(?:este|esta|la\s+presente|el\s+presente|dich[ao]|l[ao]s?|el)|del(?:\s+presente)?)\s+"
    r"(?:contrato|convenio|instrumento|acuerdo|anexo|documento|escrito|demanda|contestacion|clausula"
    r"|capitulo|acta|estatutos?|poder|testamento|escritura|dictamen|informe|oficio|resolucion"
    r"|sentencia|tesis|jurisprudencia|codigo\s+de\s+etica|manual|politica|programa|proyecto"
    r"|pliego|anexos|bases|lineamientos|reglas\s+de\s+operacion)(?![a-zñ])"
)
_MESES = (
    "enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|setiembre|octubre"
    "|noviembre|diciembre"
)
_DIAS_LETRA = [
    "uno",
    "primero",
    "dos",
    "tres",
    "cuatro",
    "cinco",
    "seis",
    "siete",
    "ocho",
    "nueve",
    "diez",
    "once",
    "doce",
    "trece",
    "catorce",
    "quince",
    "dieciseis",
    "diecisiete",
    "dieciocho",
    "diecinueve",
    "veinte",
    "veintiuno",
    "veintidos",
    "veintitres",
    "veinticuatro",
    "veinticinco",
    "veintiseis",
    "veintisiete",
    "veintiocho",
    "veintinueve",
    "treinta",
]
_DECENAS = {"treinta": 30, "cuarenta": 40, "cincuenta": 50, "sesenta": 60, "setenta": 70}
_DECENAS |= {"ochenta": 80, "noventa": 90}
_NUM_LETRA = {p: i for i, p in enumerate((p for p in _DIAS_LETRA if p != "primero"), 1)}
_NUM_LETRA |= {"primero": 1, "un": 1, "treinta y uno": 31, **_DECENAS}
_ANIO_LETRA = (
    r"(?:mil\s+novecientos|dos\s+mil)(?:\s+(?:"
    + "|".join(sorted({*_DECENAS, *_DIAS_LETRA}, key=lambda s: (-len(s), s)))
    + r")(?:\s+y\s+(?:un[oa]?|dos|tres|cuatro|cinco|seis|siete|ocho|nueve))?)?"
)
CALIFICA = re.compile(
    r"\s*,?\s*(?:(?P<abroga>que\s+se\s+abroga|abrogad[ao]|que\s+fue\s+abrogad[ao]|derogad[ao]"
    r"|(?:anterior|antigu[ao])(?!\s+(?:articulo|mente)))(?![a-zñ])"
    r"|(?:vigente|en\s+vigor)\s+(?:(?P<hasta>hasta\s+(?:el\s+)?)|al\s+|el\s+|en\s+(?:el\s+)?(?:ano\s+)?)"
    r"(?:(?:dia\s+)?(?P<dia>\d{1,2}|"
    + "|".join(sorted({*_DIAS_LETRA, r"treinta\s+y\s+uno"}, key=lambda s: (-len(s), s)))
    + rf")(?:o)?\s+de\s+(?P<mes>{_MESES})\s+(?:de(?:l)?\s+)?)?(?P<anio>(?:19|20)\d\d|{_ANIO_LETRA}))"
    r"(?![\da-zñ])"
)
# «el artículo 10 de los estatutos sociales»: «el mismo ordenamiento» que sigue ya no es la ley.
ESTATUTOS = re.compile(
    r"\d\s*,?\s*(?:de\s+(?:los|sus)|del)\s+(?:estatutos?(?:\s+sociales)?|reglamento\s+interior)(?![a-zñ])"
)
# «Ley de Planeación y Prospectiva del Estado de Hidalgo»: termina en una entidad.
HASTA_ESTADO = re.compile(
    r"(?<![a-zñ])(?:del|para\s+el|en\s+el|para\s+del)\s+estado(?![a-zñ])|(?<![a-zñ])(?:ciudad\s+de\s+mexico|distrito\s+federal)(?![a-zñ])"
)
INSTITUCION = re.compile(
    r"(?<![a-zñ])(?:juez|jueza|juzgad|tribunal|sala|secretari|institut|congreso|diario|periodico|gobierno|fiscal[ií]|poder|registro|notari|publicad)"
)
HUECO = re.compile(r"^\s*[,;]?\s*(?:(?:y|e|asi\s+como)\s+)?$")
# «La LFT, en su artículo 5», «la Ley de Amparo establece en sus artículos 1 y 2»: entre el
# nombre de la ley y el ancla, a lo más dos palabras que no abren otro sustantivo.
EN_SU = re.compile(
    r"\s*,?\s*(?:(?:que|la\s+cual|el\s+cual)\s+)?"
    r"(?:(?!(?:al|del|de|la|el|los|las|lo|un|una|y|e|o|u|que|a|con|por|para|en|sus?|ley|codigo"
    r"|reglamento|decreto|acuerdo|norma)(?![a-zñ]))[a-zñ]+\s*,?\s*){0,2}"
    r"en\s+sus?\s+$"
    # «LFT, artículos 76 y 80», «Código de Comercio: artículo 75».
    r"|\s*[,:]\s*$"
)
# Antes del ancla, en la misma línea, sólo marcas de formato; después de la etiqueta, «-» o «**».
ROTULO_ANTES = re.compile(r"[\s*#>_]*$")
ROTULO_DESPUES = re.compile(r"\s*(?:[-–]|\*\*)")
# Frases de decretos de reforma: la ley nombrada al final vale para toda la lista.
REFORMA = re.compile(
    r"(?<![a-zñ])(?:se\s+(?:reforman?|adicionan?|derogan?|modifican?)"
    r"|(?:las\s+)?(?:reformas|adiciones|derogaciones|modificaciones)\s+al?)(?![a-zñ])"
)
TRANSITORIO = re.compile(r"\s*,?\s*(?:transitorios?)(?![a-zñ])")

BARE_CONSTITUCIONAL = re.compile(
    r"(?<![a-zñ0-9.,/$-])(?=\d{1,3}(?:o\.?)?(?:(?:\s*,\s*|\s*,?\s+[ye]\s+)\d{1,3}(?:o\.?)?)*"
    r"\s+constitucional(?:es)?(?![a-zñ]))"
)


@dataclass
class LeyCitada:
    """La ley a la que apunta una cita, tal como se resolvió."""

    tipo: str  # "corpus" | "fuera" | "desconocida" | "sin_ley"
    escrito: str = ""  # como aparece en el texto: "CFF", "constitucionales"
    ley: Ley | None = None
    motivo: str = ""  # para sin_ley y desconocida
    aviso: str = ""  # aviso de abreviatura ambigua

    @property
    def slug(self) -> str | None:
        return self.ley.slug if self.ley else None


@dataclass
class Cita:
    inicio: int  # posición en el texto original (inicio del grupo de la cita)
    fin: int
    texto: str  # el fragmento citado, tal cual
    articulo: str  # clave: "17-a", "3-bis"
    etiqueta: str  # "17-A", "3 Bis"
    ley: LeyCitada
    fraccion: str | None = None  # en romanos, mayúsculas: "VIII"
    inciso: str | None = None
    apartado: str | None = None
    parrafo: str | None = None  # sólo informativo: no se verifica
    en_rango: bool = False  # artículo intermedio de "artículos 1 a 5"
    fecha: str | None = None  # fecha propia: "vigente hasta el 31 de diciembre de 2013"
    hasta: bool = False  # «hasta» ese día, no «al» ese día
    anio: int | None = None  # «Ley de Amparo de 1936»
    # «artículo 123 A»: si la ley no tiene un 123-A, puede ser el apartado A del 123.
    alterna: str | None = None

    def describir(self) -> str:
        partes = [f"art. {self.etiqueta}"]
        if self.apartado:
            partes.append(f"apartado {self.apartado}")
        if self.fraccion:
            partes.append(f"fr. {self.fraccion}")
        if self.inciso:
            partes.append(f"inciso {self.inciso})")
        return ", ".join(partes)


@dataclass
class _Detalles:
    fracciones: list[str] = field(default_factory=list)
    inciso: str | None = None
    apartado: str | None = None
    parrafo: str | None = None

    def vacio(self) -> bool:
        return not (self.fracciones or self.inciso or self.apartado or self.parrafo)

    def mezclar(self, otro: _Detalles) -> None:
        self.fracciones = self.fracciones or otro.fracciones
        self.inciso = self.inciso or otro.inciso
        self.apartado = self.apartado or otro.apartado
        self.parrafo = self.parrafo or otro.parrafo


@dataclass
class _Item:
    etiqueta: Etiqueta
    inicio: int
    fin: int
    detalles: _Detalles
    rango_al_siguiente: bool = False
    extra: list[_Detalles] = field(default_factory=list)  # otras partes citadas antes
    suelta: bool = False  # «2448 D», con espacio


@dataclass
class _Grupo:
    inicio: int
    fin: int
    items: list[_Item]
    ley: tuple[str, object, str] | None  # (tipo, valor, escrito)
    transitorio: bool = False
    fecha: str | None = None  # "vigente hasta el 31 de diciembre de 2013"
    abrogada: bool = False  # "de la Ley ... que se abroga"
    hasta: bool = False
    anio: int | None = None


# «artículos 40 a 84» se expande; un salto mayor suele ser otra cosa (un año, un monto).
RANGO_MAXIMO = 150

_ORD_VALOR = {
    "primera": 1,
    "segunda": 2,
    "tercera": 3,
    "cuarta": 4,
    "quinta": 5,
    "sexta": 6,
    "septima": 7,
    "octava": 8,
    "novena": 9,
    "decima": 10,
    "undecima": 11,
    "duodecima": 12,
    "decimoprimera": 11,
    "decimosegunda": 12,
    "decimotercera": 13,
    "decimocuarta": 14,
    "decimoquinta": 15,
}


def _valor(parte: str) -> int | None:
    return _ORD_VALOR.get(parte) or romano_a_entero(parte)


def _romanos(texto: str) -> list[str]:
    """``viii`` -> ["VIII"]; ``i a x`` -> ["I", ..., "X"]; ``segunda`` -> ["II"]."""
    salida: list[str] = []
    rango = False
    for parte in re.split(r"\s*(,|(?<![-\w])(?:y|e|o|a\s+la|a|al)\b)\s*", texto):
        parte = parte.strip()
        if parte in ("a", "al") or parte.startswith("a "):
            rango = True
            continue
        if not parte or parte in (",", "y", "e", "o"):
            continue
        bis = ""
        if m := re.search(
            r"\s+((?:bis|ter|quater|quinquies|sexies|septies|octies|nonies)(?:\s+\d)?)$", parte
        ):
            parte, bis = parte[: m.start()], " " + m[1].capitalize()
        elif m := re.search(r"-([a-zñ])$", parte):
            parte, bis = parte[: m.start()], "-" + m[1].upper()
        valor = _valor(parte)
        if valor is None:
            continue
        if rango and salida and not bis and not re.search(r"[ -]", salida[-1]):
            inicio = romano_a_entero(salida[-1].lower()) or 0
            salida += [entero_a_romano(n) for n in range(inicio + 1, valor) if valor - inicio <= 40]
        rango = False
        salida.append(entero_a_romano(valor) + bis)
    return salida


def _leer_detalles(f: str, o: str, pos: int) -> tuple[_Detalles, int]:
    d = _Detalles()
    mas_fracciones = False
    while True:
        m = DET_FRACCION.match(f, pos)
        if not m and (d.inciso or d.parrafo) and not d.fracciones:
            m = DET_DE_FRACCION.match(f, pos)
        if m:
            romanos = _romanos(m[1])
            if not romanos or d.fracciones:
                break
            d.fracciones = romanos
        elif m := DET_APARTADO.match(f, pos):
            if d.apartado:
                break
            d.apartado = m[1].upper()
        elif m := DET_INCISO.match(f, pos):
            if d.inciso and not mas_fracciones:
                break
            if not mas_fracciones:
                d.inciso = m[1]
        elif m := DET_NUMERAL.match(f, pos):
            pass
        elif m := DET_PARRAFO.match(f, pos):
            d.parrafo = d.parrafo or o[m.start() : m.end()].strip(" ,")
        elif (
            d.fracciones
            and (d.inciso or d.parrafo)
            and (m := DET_MAS_FRACCIONES.match(f, pos))
            and (romanos := _romanos(m[1]))
        ):
            # El inciso era sólo de la primera fracción: no se verifica para ninguna.
            d.fracciones += [r for r in romanos if r not in d.fracciones]
            d.inciso, mas_fracciones = None, True
        else:
            break
        pos = m.end()
    return d, pos


CORTE = re.compile(r"[;,.:]|(?<![a-zñ])(?:y|e|o|se)(?![a-zñ])")

# «106 con un inciso c) a la fracción XVII, y …», «Apartado B, fracción V; y …»: la fracción
# completa al artículo que va antes, no al que sigue.
ES_DE_ANTES = re.compile(
    r"(?:(?<![a-zñ])con(?:\s+(?:un|una|el|la|los|las))?|apartado\s+[a-z]\)?\s*,?|\d\s*(?:o\.?)?\s*,?)\s*$"
)


def _unidades_previas(
    f: str, pos: int, tope: int, apartado: str | None
) -> tuple[list[_Detalles], int]:
    """Las otras partes del mismo artículo citadas justo antes de ``pos``.

    «el inciso c) de la fracción I y en la fracción V del artículo 82»: la fracción V ya la
    leyó PREVIO; ésta devuelve la fracción I, inciso c). No pasa de ``tope``, donde terminó
    la cita anterior: lo que hay antes es de otro artículo.
    """
    salida: list[_Detalles] = []
    while True:
        # Se busca en el recorte, no con pos/endpos: así coincide con verifica.js.
        base = max(tope, pos - 160, f.rfind("\n", 0, pos) + 1)
        m = PREVIO_LISTA.search(f[base:pos])
        if not m:
            break
        inicio = base + m.start()
        fracciones = _romanos(m["fr"])
        if (
            not fracciones
            or (tope and not CORTE.search(f[tope : inicio + 1]))
            or ES_DE_ANTES.search(f[max(tope, inicio - 30) : inicio])
        ):
            break  # es parte de la cita anterior
        salida.insert(
            0,
            _Detalles(
                fracciones=fracciones,
                inciso=m["inc"],
                apartado=m["ap"].upper() if m["ap"] else apartado,
            ),
        )
        pos = inicio
    return salida, pos


def _casar_etiqueta(f: str, pos: int, punto: bool = False) -> re.Match | None:
    if punto:
        return ETIQUETA_PUNTO.match(f, pos)
    m = ETIQUETA.match(f, pos)
    if m and m[3] and int(m[3]) >= int(m[1]):
        m = ETIQUETA_SIN_GUION.match(f, pos)
    return m


def _etiqueta(m: re.Match) -> Etiqueta:
    sufijo: list[str] = [g for g in (m[3], m[4], m[5]) if g]
    for token in (m[6] or "").replace("-", " ").split():
        if sufijo and (token.isdigit() or len(token) == 1 or es_romano_corto(token)):
            sufijo.append(token)
        elif token in SUFIJOS:
            sufijo.append(SUFIJOS[token])
        else:  # "bis1"
            mm = re.match(r"([a-z]+)(\d)$", token)
            if mm and mm[1] in SUFIJOS:
                sufijo += [SUFIJOS[mm[1]], mm[2]]
    numero, punto, subpunto = [*(int(n) for n in m[1].split(".")), None, None][:3]
    return Etiqueta(numero=numero, sufijo=tuple(sufijo), punto=punto, subpunto=subpunto)


def _cardinal(palabras: str) -> int:
    """«dos mil quinientos cincuenta y cuatro» -> 2554; «noveno» -> 9."""
    total = parcial = 0
    cientos = _CIENTOS.split("|")
    for p in palabras.split():
        if p == "mil":
            total, parcial = total + (parcial or 1) * 1000, 0
        elif p in _ORDINAL:
            parcial += _ORDINAL[p]
        elif p in cientos:
            parcial += 100 * max(1, cientos.index(p))
        elif p != "y":
            parcial += _NUM_LETRA.get(p) or {"veintiun": 21}[p]
    return total + parcial


def _en_cifras(m: re.Match) -> str:
    n = _cardinal(m[2])
    cifra = entero_a_romano(n).lower() if m[1].startswith("fraccion") else str(n)
    # Mismo largo; si no cabe o no es un número de artículo, se queda como está.
    if len(cifra) >= len(m[2]) or not 0 < n < 10000:
        return m[0]
    return m[1] + cifra + " " * (len(m[2]) - len(cifra))


def doblar_etiquetas(texto: str) -> str:
    """``doblar``, con las letras sueltas unidas a su número: «2448 D» -> «2448-d»."""
    f = list(doblar(texto))
    for m in LETRA_SUELTA.finditer(texto):
        f[m.end() - 2] = "-"
    doblado = "".join(f)
    # Mismo largo siempre: las posiciones son las del original.
    doblado = CON_PALABRAS.sub(_en_cifras, doblado)
    doblado = MILES.sub(r" \1\2", doblado)
    return CON_LETRA.sub(lambda m: m[0][: -len(m[1])] + " " * len(m[1]), doblado)


def _leer_ley(
    f: str, o: str, pos: int, cat: Catalogo
) -> tuple[tuple[str, object, str], int] | None:
    if m := LEY_CONSTITUCIONAL.match(f, pos):
        return ("ley", cat.por_slug["cpeum"], o[m.start() : m.end()].strip(" ,")), m.end()
    m = LEY_DE.match(f, pos)
    if not m:
        return _ley_pegada(f, o, pos, cat)
    q = m.end()
    if mm := LEY_CALIFICADA.match(f, q):
        q = mm.end()
    if (mm := LEY_VIEJA.match(f, q)) and (vieja := cat.por_nombre(f, mm.end())):
        escrito = o[q : vieja[1]]
        return ("abrogada", vieja[0], escrito), vieja[1]
    if mm := LEY_ESTA.match(f, q):
        tipo = "decreto" if f[q : mm.end()].endswith("decreto") else "esta"
        return (tipo, None, o[q : mm.end()]), mm.end()
    # Nombre conocido (el más largo) o abreviatura.
    por_nombre = cat.por_nombre(f, q)
    if mm := LEY_ANTERIOR.match(f, q):
        # "la citada Ley Federal del Trabajo": si sigue un nombre, manda el nombre. «La misma
        # Constitución» no agrega nombre: es la que se venía citando.
        nombre_despues = None
        for salto in re.finditer(r"\s+", f[q : mm.end()]):
            nombre_despues = cat.por_nombre(f, q + salto.end())
            if nombre_despues:
                break
        if not nombre_despues or nombre_despues[1] <= mm.end():
            return ("anterior", nombre_despues and nombre_despues[0], o[q : mm.end()]), mm.end()
        por_nombre = nombre_despues
    if por_nombre:
        ley, fin = por_nombre
        if ley.ambigua and (otra := _por_palabras(f, o, q, cat)):
            return otra
        if (ley.slug and not ley.estatal) or ley.ambigua:
            ajena = AJENA.match(f, fin)
            if ajena and NO_AJENA.match(f, fin):
                ajena = None
            loc = LOCAL.match(f, fin)
            mas = None if ajena or loc else _nombre_sigue(f, o, q, fin)
            if ajena or loc or mas:
                if (otra := _por_palabras(f, o, q, cat)) and otra[0][1].estatal:
                    return otra
                fin_local = mas or _fin_nombre(o, (loc or ajena).end())
                escrito = o[q:fin_local]
                return ("desconocida" if mas else "local", escrito, escrito), fin_local
        if (m := OTRO_ANIO.match(f, fin)) and ley.slug:
            escrito = o[q : m.end()]
            return ("ley" if m[1] in ley.nombre else "otro_anio", ley, escrito), m.end()
        return ("ley", ley, o[q:fin]), fin
    if ab := cat.por_abreviatura(o, q):
        ley, fin, escrito = ab
        return ("ley", ley, escrito), fin
    if otra := _por_palabras(f, o, q, cat):
        return otra
    if mm := NOMBRE_GENERICO.match(o, q):
        nombre = _recortar_nombre(o[q : mm.end()])
        if nombre and nombre.split()[0] in ("Norma", "NOM"):
            return ("reglamento", nombre, nombre), q + len(nombre)
        if nombre and len(nombre.split()) >= 2 and any(c.isupper() for c in nombre[3:]):
            tipo = "reglamento" if doblar(nombre).startswith("reglamento") else "desconocida"
            if LOCAL.search(doblar(nombre)):
                tipo = "local"
            return (tipo, nombre, nombre), q + len(nombre)
    if mm := ABREV_DESCONOCIDA.match(o, q):
        return ("abreviatura", mm[0], mm[0]), mm.end()
    if mm := LEY_SOLA.match(f, q):
        return ("definida", None, o[q : mm.end()]), mm.end()
    return None


def _ley_pegada(
    f: str, o: str, pos: int, cat: Catalogo
) -> tuple[tuple[str, object, str], int] | None:
    """«art. 87 LFT», «artículo 89, LGSM», «artículo 5, Ley Federal del Trabajo»."""
    m = LEY_PEGADA.match(f, pos)
    if not m:
        return None
    q = m.end()
    ab = cat.por_abreviatura(o, q)
    if ab and len(ab[2].replace(".", "")) >= 3:
        # «artículo 5, LFT, artículo 6»: la abreviatura abre otra lista.
        return None if EN_LISTA.match(f, ab[1]) else (("ley", ab[0], ab[2]), ab[1])
    nombre = cat.por_nombre(f, q) if o[q : q + 1].isupper() else None
    if nombre and " " in f[q : nombre[1]] and not EN_LISTA.match(f, nombre[1]):
        if AJENA.match(f, nombre[1]) or LOCAL.match(f, nombre[1]):
            return None
        return ("ley", nombre[0], o[q : nombre[1]]), nombre[1]
    return None


def _nombre_sigue(f: str, o: str, q: int, fin: int) -> int | None:
    """Dónde termina el nombre si sigue después del que se conoce, o None.

    «Ley de Planeación para el Desarrollo del Estado de Puebla» no es la Ley de Planeación. Sólo
    con mayúsculas de título: en «LEY FEDERAL DEL TRABAJO EN VIGOR» no se puede distinguir.
    """
    if o[q:fin].isupper():
        return None
    # Sin pasar de renglón: lo que sigue puede ser otro título.
    m = NOMBRE_GENERICO.match(o[: o.find("\n", fin)] if "\n" in o[fin:] else o, q)
    if not m or m.end() <= fin:
        return None
    cola = f[fin : m.end()]
    if HASTA_ESTADO.search(cola) and not INSTITUCION.search(cola):
        return q + len(_recortar_nombre(o[q : m.end()]))
    # Hasta la siguiente conjunción o coma: «Ley de Amparo y del Código Civil» son dos.
    if not SIGUE_NOMBRE.match(m.string, fin):
        return None
    corte = re.search(r"\s+(?:y|e)\s|,", o[fin : m.end()])
    hasta = fin + corte.start() if corte else m.end()
    return q + len(_recortar_nombre(o[q:hasta]))


def _por_palabras(
    f: str, o: str, pos: int, cat: Catalogo
) -> tuple[tuple[str, object, str], int] | None:
    """«Ley Ganadera para Yucatán»: la ley con las mismas palabras, si sólo hay una."""
    nombres = []
    if m := NOMBRE_GENERICO.match(o, pos):
        nombres.append(_recortar_nombre(m[0]))
    if m := HASTA_ENTIDAD.match(f, pos):
        nombres.append(o[pos : m.end()])
    for nombre in nombres:
        # «Código Civil vigente en el Estado de Nuevo León»
        if nombre and (ley := cat.por_palabras(VIGENTE_EN.sub(" ", nombre))):
            return ("ley", ley, nombre), pos + len(nombre)
    return None


def _fin_nombre(o: str, pos: int) -> int:
    m = re.match(
        r"(?:\s+(?:[A-ZÁÉÍÓÚÑ][\wÁÉÍÓÚÑáéíóúñ]*|de|del|la|y)(?![\wÁÉÍÓÚÑáéíóúñ]))*", o[pos:]
    )
    texto = o[pos : pos + (m.end() if m else 0)]
    recorte = _recortar_nombre("x" + texto)[1:]
    return pos + len(recorte)


_CONECTORES = {"de", "del", "la", "las", "los", "el", "y", "e", "en", "para", "sobre", "al", "a"}
_CONECTORES |= {"por", "contra", "con"}


def _recortar_nombre(nombre: str) -> str:
    palabras = nombre.rstrip(" ,").split(" ")
    while palabras and (palabras[-1] in _CONECTORES or not palabras[-1]):
        palabras.pop()
    return " ".join(palabras).rstrip(",")


_CON_PUNTO = re.compile(r"\d\.\d")


def _leer_grupo(f: str, o: str, pos: int, cat: Catalogo) -> _Grupo | None:
    if _CON_PUNTO.search(f[pos : pos + 400]):
        g = _leer_grupo_de(f, o, pos, cat, punto=True)
        if (
            g
            and g.ley
            and g.ley[0] == "ley"
            and g.ley[1].decimales
            and any(i.etiqueta.punto is not None for i in g.items)
        ):
            return g
    return _leer_grupo_de(f, o, pos, cat)


def _leer_grupo_de(f: str, o: str, pos: int, cat: Catalogo, punto: bool = False) -> _Grupo | None:
    items: list[_Item] = []
    inicio = pos
    while True:
        m = _casar_etiqueta(f, pos, punto)
        if not m:
            break
        item = _Item(
            etiqueta=_etiqueta(m),
            inicio=m.start(),
            fin=m.end(),
            detalles=_Detalles(),
            suelta=bool(LETRA_SUELTA.match(o, m.start())),
        )
        pos = m.end()
        item.detalles, pos = _leer_detalles(f, o, pos)
        items.append(item)
        if r := RANGO.match(f, pos):
            item.rango_al_siguiente = True
            pos = r.end()
            continue
        if s := SEPARADOR.match(f, pos):
            # No partir "artículo 5, y de la ley" ni comerse un número que no es artículo.
            if (ETIQUETA_PUNTO if punto else ETIQUETA).match(f, s.end()):
                pos = s.end()
                continue
        break
    if not items:
        return None
    if items[-1].rango_al_siguiente:
        items[-1].rango_al_siguiente = False
    if d := DEMAS.match(f, pos):
        pos = d.end()
    if NO_ES_LEY.match(f, pos):
        # «del Estatuto Jurídico para los Trabajadores…» sí es una ley, si está en el catálogo.
        m = LEY_DE.match(f, pos)
        if not (m and cat.por_nombre(f, m.end())):
            return None
    transitorio = False
    if t := TRANSITORIO.match(f, pos):
        transitorio = True
        pos = t.end()  # «artículo 14 Transitorio de la Ley ...»: la ley va después
    ley = _leer_ley(f, o, pos, cat)
    fin = items[-1].fin
    fecha = None
    abrogada = hasta = False
    anio = None
    if ley:
        ley, pos = ley
        if ley[0] == "abrogada":
            ley, abrogada = ("ley", ley[1], ley[2]), True
        if ley[0] == "ley" and (m := ANIO_LEY.match(f, pos)) and m[1] not in f[pos - 5 : pos]:
            anio = int(m[1])
            pos = m.end()
        if cal := CALIFICA.match(f, pos):
            abrogada = abrogada or bool(cal["abroga"])
            fecha = None if abrogada else _fecha_calificada(cal)
            hasta = bool(cal["hasta"])
            pos = cal.end()
        fin = pos
        despues, pos2 = _leer_detalles(f, o, pos)
        if not despues.vacio() and len(items) == 1:
            items[0].detalles.mezclar(despues)
            fin = pos2
    else:
        fin = pos  # incluye detalles sueltos al final ("artículo 14, fracción II")
    return _Grupo(
        inicio=inicio,
        fin=fin,
        items=items,
        ley=ley,
        transitorio=transitorio,
        fecha=fecha,
        abrogada=abrogada,
        hasta=hasta,
        anio=anio,
    )


_NUM_MES = {
    m: i
    for i, m in enumerate(
        [
            "enero",
            "febrero",
            "marzo",
            "abril",
            "mayo",
            "junio",
            "julio",
            "agosto",
            "septiembre",
            "octubre",
            "noviembre",
            "diciembre",
        ],
        1,
    )
}
_NUM_MES["setiembre"] = 9


def _numero_letra(texto: str) -> int:
    """«treinta y uno» -> 31, «mil novecientos noventa y cinco» -> 1995."""
    t = re.sub(r"\s+", " ", texto)
    if t.isdigit():
        return int(t)
    base = 0
    for prefijo, valor in (("mil novecientos", 1900), ("dos mil", 2000)):
        if t.startswith(prefijo):
            base, t = valor, t[len(prefijo) :].strip()
    if t in _NUM_LETRA or not t:
        return base + _NUM_LETRA.get(t, 0)
    decena, _, unidad = t.partition(" y ")
    return base + _NUM_LETRA.get(decena, 0) + _NUM_LETRA.get(unidad, 1)


def _fecha_calificada(m: re.Match) -> str:
    """«vigente hasta el 31 de diciembre de 2013» -> 2013-12-31; sólo el año, fin de año.

    Un día que no existe («31 de noviembre») se toma como el último del mes.
    """
    anio = _numero_letra(m["anio"])
    if m["mes"] and m["dia"]:
        mes = _NUM_MES[m["mes"]]
        dia = max(1, min(_numero_letra(m["dia"]), monthrange(anio, mes)[1]))
        return f"{anio:04d}-{mes:02d}-{dia:02d}"
    return f"{anio:04d}-12-31"


_SUSTANTIVO = re.compile(r"(?<![a-z])(ley|codigo|constitucion)(?![a-z])")


def _encaja(sustantivo: str | None, cita: LeyCitada) -> bool:
    if not sustantivo:
        return True
    nombre = doblar(cita.ley.nombre if cita.ley else cita.escrito)
    if sustantivo == "constitucion":
        return cita.slug == "cpeum" or nombre.startswith("constitucion")
    return nombre.startswith(sustantivo)


_COMILLAS = {"“": "”", "«": "»"}


def _comilla_abierta(f: str, pos: int) -> int | None:
    """Dónde abre la cita textual que sigue abierta en la línea antes de ``pos``."""
    inicio = f.rfind("\n", 0, pos) + 1
    pila: list[int] = []
    for i in range(inicio, pos):
        c = f[i]
        if c in _COMILLAS:
            pila.append(i)
        elif c in _COMILLAS.values():
            if pila and _COMILLAS.get(f[pila[-1]]) == c:
                pila.pop()
        elif c == '"':
            if pila and f[pila[-1]] == '"':
                pila.pop()
            else:
                pila.append(i)
    return pila[0] if pila else None


class _Contexto:
    """Resuelve la ley de cada grupo; «del mismo ordenamiento» mira hacia atrás."""

    def __init__(
        self,
        ley_por_omision: Ley | None,
        menciones: list[tuple[int, LeyCitada]],
        texto: str = "",
    ) -> None:
        self.por_omision = ley_por_omision
        self.historia = list(menciones)  # (posición final, ley), en cualquier orden
        self.texto = texto  # doblado

    def _citada(self, pos: int, escrito: str) -> LeyCitada | None:
        """«la presente Ley» dentro de comillas es la ley de la que se copió el texto.

        Si antes de abrir las comillas, en la misma línea, se nombra una sola ley, es esa;
        si se nombran varias, no se sabe cuál es.
        """
        abre = _comilla_abierta(self.texto, pos)
        if abre is None:
            return None
        inicio = self.texto.rfind("\n", 0, abre) + 1
        vistas: dict[str, LeyCitada] = {}
        for fin, cita in self.historia:
            if inicio <= fin <= abre:
                vistas.setdefault(doblar(cita.ley.nombre if cita.ley else cita.escrito), cita)
        if len(vistas) == 1:
            base = next(iter(vistas.values()))
            return LeyCitada(
                tipo=base.tipo, escrito=escrito, ley=base.ley, motivo=base.motivo, aviso=base.aviso
            )
        if len(vistas) > 1:
            return LeyCitada(
                tipo="desconocida",
                escrito=escrito,
                motivo=f"«{escrito}» está dentro de una cita textual y antes se nombran varias "
                "leyes; no se sabe de cuál se copió.",
            )
        return None

    def _anterior(self, pos: int, sustantivo: str | None) -> LeyCitada | None:
        mejor: tuple[int, LeyCitada] | None = None
        for fin, cita in self.historia:
            if fin <= pos and _encaja(sustantivo, cita) and (mejor is None or fin > mejor[0]):
                mejor = (fin, cita)
        return mejor[1] if mejor else None

    def resolver(self, spec: tuple[str, object, str] | None, pos: int, fin: int) -> LeyCitada:
        if spec is None:
            if self.por_omision:
                return LeyCitada(tipo=_tipo(self.por_omision), ley=self.por_omision)
            return LeyCitada(tipo="sin_ley", motivo="La cita no dice de qué ley es.")
        tipo, valor, escrito = spec
        if tipo == "ley":
            assert isinstance(valor, Ley)
            aviso = valor.avisos_abreviatura.get(escrito, "")
            r = LeyCitada(tipo=_tipo(valor), escrito=escrito, ley=valor, aviso=aviso)
            self.historia.append((fin, r))
            return r
        if tipo == "anterior":
            m = _SUSTANTIVO.search(doblar(escrito))
            base = self._anterior(pos, m[1] if m else None)
            if base:
                return LeyCitada(
                    tipo=base.tipo,
                    escrito=escrito,
                    ley=base.ley,
                    motivo=base.motivo,
                    aviso=base.aviso,
                )
            if self.por_omision:
                return LeyCitada(
                    tipo=_tipo(self.por_omision), escrito=escrito, ley=self.por_omision
                )
            if isinstance(valor, Ley):  # «la citada Constitución», sin otra antes
                return LeyCitada(tipo=_tipo(valor), escrito=escrito, ley=valor)
            return LeyCitada(
                tipo="sin_ley",
                escrito=escrito,
                motivo=f"«{escrito}» no tiene una ley anterior a la cual referirse.",
            )
        if tipo == "esta" and (citada := self._citada(pos, escrito)):
            return citada
        if tipo in ("esta", "definida"):
            if self.por_omision:
                return LeyCitada(
                    tipo=_tipo(self.por_omision), escrito=escrito, ley=self.por_omision
                )
            return LeyCitada(
                tipo="sin_ley",
                escrito=escrito,
                motivo=f"«{escrito}» depende del documento; indica la ley por omisión para verificarla.",
            )
        if tipo == "decreto":
            return LeyCitada(
                tipo="desconocida",
                escrito=escrito,
                motivo="Se refiere al propio decreto, no a una ley del archivo.",
            )
        motivos = {
            "local": "Parece una ley o código local, y no es de los que tiene el archivo.",
            "reglamento": "No es uno de los reglamentos de leyes federales que tiene el archivo.",
            "desconocida": "Ley no reconocida.",
            "abreviatura": "Abreviatura no reconocida.",
            "otro_anio": "Es la ley de otro año; el archivo sólo tiene la más reciente.",
        }
        r = LeyCitada(tipo="desconocida", escrito=escrito, motivo=motivos[tipo])
        self.historia.append((fin, r))
        return r


def _menciones(f: str, o: str, cat: Catalogo) -> list[tuple[int, LeyCitada]]:
    """Nombres de leyes que aparecen en el texto aunque no acompañen a una cita."""
    salida: list[tuple[int, LeyCitada]] = []
    for inicio, fin, ley in cat.menciones(f):
        if o[inicio].isupper():  # "la constitución de la sociedad" no es la Constitución
            salida.append((fin, LeyCitada(tipo=_tipo(ley), escrito=o[inicio:fin], ley=ley)))
    for m in cat.patron_abreviaturas().finditer(o):
        ley = cat.abreviaturas.get(m[0])
        if ley:
            salida.append((m.end(), LeyCitada(tipo=_tipo(ley), escrito=m[0], ley=ley)))
    return salida


_LETRAS = "abcdefghijklmnñopqrstuvwxyz"


def _tipo(ley: Ley) -> str:
    return "corpus" if ley.en_corpus else "fuera"


def _componer(texto: str) -> tuple[str, list[int] | None]:
    """El texto con sus acentos unidos y, si cambió, la posición original de cada letra."""
    if not re.search(r"[\u0300-\u036f]", texto):
        return texto, None
    partes: list[str] = []
    posiciones: list[int] = []
    for m in re.finditer(r"[^\u0300-\u036f][\u0300-\u036f]*|[\u0300-\u036f]+", texto):
        parte = unicodedata.normalize("NFC", m[0])
        partes.append(parte)
        posiciones += [m.start()] * len(parte)
    return "".join(partes), [*posiciones, len(texto)]


def extraer(
    texto: str, *, ley_por_omision: str | None = None, cat: Catalogo | None = None
) -> list[Cita]:
    """Todas las citas a artículos de ``texto``, en orden de aparición.

    ``ley_por_omision`` (slug o abreviatura) resuelve las citas sin ley o con
    «esta Ley», «la Ley»; sin ella, esas citas salen como ``sin_ley``.
    """
    compuesto, posiciones = _componer(texto)
    if posiciones is not None:
        # Acentos separados de su letra, como los deja copiar de un PDF en la Mac.
        citas = extraer(compuesto, ley_por_omision=ley_por_omision, cat=cat)
        for cita in citas:
            cita.inicio, cita.fin = posiciones[cita.inicio], posiciones[cita.fin]
            cita.texto = texto[cita.inicio : cita.fin]
        return citas
    cat = cat or catalogo()
    omision = None
    if ley_por_omision:
        omision = cat.por_slug.get(ley_por_omision.lower()) or cat.abreviaturas.get(ley_por_omision)
    f = doblar_etiquetas(texto)
    ctx = _Contexto(omision, _menciones(f, texto, cat), f)
    for m in ESTATUTOS.finditer(f):
        escrito = texto[m.start() + 1 : m.end()].strip(" ,")
        motivo = f"«{escrito}» no es una ley del archivo."
        ctx.historia.append((m.end(), LeyCitada("desconocida", escrito, motivo=motivo)))
    grupos: list[tuple[int, _Grupo, _Detalles, int]] = []  # (inicio visible, grupo, previos, ...)
    ocupado_hasta = -1

    candidatos: list[tuple[int, int, str]] = []  # (pos, pos_tras_ancla, tipo)
    for m in ANCLA.finditer(f):
        candidatos.append((m.start(), m.end(), "ancla"))
    for m in BARE_CONSTITUCIONAL.finditer(f):
        candidatos.append((m.start(), m.start(), "bare"))
    candidatos.sort()

    for inicio, pos, tipo in candidatos:
        if inicio < ocupado_hasta:
            continue
        grupo = _leer_grupo(f, texto, pos, cat)
        if grupo is None:
            continue
        if ANCLA_NUMERAL.search(f[max(0, pos - 12) : pos]) and grupo.ley is None:
            continue  # «el numeral 9 del artículo 15»
        if (
            grupo.ley is None or grupo.transitorio or grupo.ley[0] == "decreto"
        ) and ANCLA_PALABRAS.match(f, inicio):
            continue  # «el artículo primero» de un decreto o de un contrato
        if tipo == "bare" and not (grupo.ley and doblar(grupo.ley[2]).startswith("constitucional")):
            continue
        if (
            tipo == "ancla"
            and ROTULO_ANTES.match(f[f.rfind("\n", 0, inicio) + 1 : inicio])
            and ROTULO_DESPUES.match(f, grupo.items[0].fin)
        ):
            continue  # «**ARTICULO 2o.-**»: rótulo del propio artículo, no una cita
        previos = _Detalles()
        inicio_visible = inicio if tipo == "ancla" else grupo.inicio
        if tipo == "ancla":
            ventana = f[max(0, inicio - 160) : inicio]
            if mp := PREVIO.search(ventana):
                if mp["fr"] or mp["inc"] or mp["ap1"] or mp["ap2"] or mp["par"]:
                    previos.fracciones = _romanos(mp["fr"]) if mp["fr"] else []
                    previos.inciso = mp["inc"]
                    previos.apartado = (mp["ap1"] or mp["ap2"] or "").upper() or None
                    base = max(0, inicio - 160)
                    previos.parrafo = (
                        texto[base + mp.start("par") : base + mp.end("par")] if mp["par"] else None
                    )
                    inicio_visible = max(0, inicio - 160) + mp.start()
                    inicio_visible += len(ventana[mp.start() :]) - len(
                        ventana[mp.start() :].lstrip()
                    )
                    if mp["fr"] or mp["par"]:
                        extra, inicio_visible = _unidades_previas(
                            f, inicio_visible, max(ocupado_hasta, 0), previos.apartado
                        )
                        grupo.items[0].extra = extra
        grupos.append((inicio_visible, grupo, previos, 0))
        ocupado_hasta = grupo.fin
        # Continuaciones: "artículos 5 de la LFT y 14 del CFF".
        while grupo.ley is not None:
            c = CONTINUA.match(f, grupo.fin)
            if not c:
                break
            siguiente = _leer_grupo(f, texto, c.end(), cat)
            if siguiente is None or siguiente.ley is None:
                break
            grupos.append((siguiente.inicio, siguiente, _Detalles(), 0))
            ocupado_hasta = siguiente.fin
            grupo = siguiente

    # «La LFT, en su artículo 5»: el posesivo remite a la ley nombrada justo antes.
    for inicio_visible, grupo, _, _ in grupos:
        if grupo.ley is not None or grupo.transitorio:
            continue
        antes = [(fin, cita) for fin, cita in ctx.historia if fin <= inicio_visible]
        if not antes:
            continue
        fin, cita = max(antes, key=lambda par: par[0])
        hueco = f[fin:inicio_visible]
        if cita.ley and "\n" not in hueco and EN_SU.match(hueco):
            grupo.ley = ("ley", cita.ley, cita.escrito)
    # "el párrafo quinto del artículo 25, los párrafos sexto y séptimo del artículo 27 y el
    # párrafo cuarto del artículo 28 de la Constitución": la ley del último grupo vale para
    # los anteriores si entre ellos sólo hay conectores.
    for k in range(len(grupos) - 2, -1, -1):
        actual, siguiente = grupos[k][1], grupos[k + 1]
        if actual.ley is None and siguiente[1].ley is not None and not actual.transitorio:
            hueco = f[actual.fin : siguiente[0]]
            if HUECO.match(hueco):
                actual.ley = siguiente[1].ley

    # «Las reformas a los artículos 4; 7 y 95 Bis, … y al artículo 89 de la Ley …»: en una
    # frase de reforma, la ley explícita que cierra la lista vale para los grupos sin ley de
    # la misma línea.
    for k, (_, actual, _, _) in enumerate(grupos):
        if actual.ley is not None or actual.transitorio:
            continue
        inicio_linea = f.rfind("\n", 0, actual.inicio) + 1
        if not REFORMA.search(f, inicio_linea, actual.inicio):
            continue
        for _, siguiente, _, _ in grupos[k + 1 :]:
            if "\n" in f[actual.fin : siguiente.inicio]:
                break
            if siguiente.ley is not None:
                if siguiente.ley[0] not in ("esta", "anterior", "definida", "decreto"):
                    actual.ley = siguiente.ley
                break

    citas: list[Cita] = []
    for inicio_visible, grupo, previos, _ in grupos:
        # «la fracción V del artículo 100 y el artículo 461»: la fracción es del primero.
        singular = bool(ANCLA_SINGULAR.search(f[max(0, grupo.inicio - 16) : grupo.inicio]))
        if grupo.transitorio and (
            grupo.ley is None or grupo.ley[0] in ("esta", "anterior", "definida", "decreto")
        ):
            continue
        if grupo.transitorio:
            ctx.resolver(grupo.ley, grupo.inicio, grupo.fin)  # la ley queda en la historia
            ley = LeyCitada(
                tipo="desconocida",
                escrito=f"{grupo.ley[2]} (transitorio)",
                motivo="Artículo transitorio: los transitorios no se verifican.",
            )
        elif grupo.abrogada:
            escrito = grupo.ley[2] if grupo.ley else ""
            ley = LeyCitada(
                tipo="desconocida",
                escrito=f"{escrito} (abrogada)",
                motivo="Se refiere a la ley abrogada; el archivo sólo tiene la ley vigente del mismo nombre.",
            )
            ctx.historia.append((grupo.fin, ley))
        else:
            ley = ctx.resolver(grupo.ley, grupo.inicio, grupo.fin)
        fragmento = texto[inicio_visible : grupo.fin]
        for i, item in enumerate(grupo.items):
            detalles = _Detalles(
                fracciones=list(item.detalles.fracciones),
                inciso=item.detalles.inciso,
                apartado=item.detalles.apartado,
                parrafo=item.detalles.parrafo,
            )
            if len(grupo.items) == 1 or (i == 0 and singular):
                detalles.mezclar(previos)
            else:
                item.extra = []
            etiquetas = [(item.etiqueta, False)]
            if item.rango_al_siguiente and i + 1 < len(grupo.items):
                sig = grupo.items[i + 1].etiqueta
                a, b = item.etiqueta, sig
                if a.punto is not None or b.punto is not None:
                    # «artículos 7.32 a 7.40»: sólo dentro del mismo libro.
                    if (
                        a.numero == b.numero
                        and a.punto is not None
                        and b.punto is not None
                        and a.subpunto is None
                        and b.subpunto is None
                        and not a.sufijo
                        and not b.sufijo
                        and 0 < b.punto - a.punto <= RANGO_MAXIMO
                    ):
                        etiquetas += [
                            (Etiqueta(numero=a.numero, punto=n), True)
                            for n in range(a.punto + 1, b.punto)
                        ]
                elif not a.sufijo and not b.sufijo and 0 < b.numero - a.numero <= RANGO_MAXIMO:
                    etiquetas += [(Etiqueta(numero=n), True) for n in range(a.numero + 1, b.numero)]
                elif (
                    a.numero == b.numero
                    and len(a.sufijo) == 1
                    and len(b.sufijo) == 1
                    and a.sufijo[0] in _LETRAS
                    and b.sufijo[0] in _LETRAS
                    and _LETRAS.index(a.sufijo[0]) < _LETRAS.index(b.sufijo[0])
                ):
                    # «artículos 87-B a 87-Ñ»
                    desde, hasta = _LETRAS.index(a.sufijo[0]), _LETRAS.index(b.sufijo[0])
                    etiquetas += [
                        (Etiqueta(numero=a.numero, sufijo=(letra,)), True)
                        for letra in _LETRAS[desde + 1 : hasta]
                    ]
            partes = [(etiqueta, en_rango, detalles) for etiqueta, en_rango in etiquetas]
            partes = [(item.etiqueta, False, extra) for extra in item.extra] + partes
            for etiqueta, en_rango, det in partes:
                for fr in det.fracciones or [None]:
                    citas.append(
                        Cita(
                            inicio=inicio_visible,
                            fin=grupo.fin,
                            texto=fragmento,
                            articulo=etiqueta.clave,
                            etiqueta=etiqueta.texto,
                            ley=ley,
                            fraccion=fr,
                            inciso=det.inciso if not en_rango else None,
                            apartado=det.apartado if not en_rango else None,
                            parrafo=det.parrafo if not en_rango else None,
                            en_rango=en_rango,
                            fecha=grupo.fecha,
                            hasta=grupo.hasta,
                            anio=grupo.anio,
                            alterna=(
                                "-".join([etiqueta.cabeza, *etiqueta.sufijo[:-1]])
                                if item.suelta and not en_rango and etiqueta.sufijo
                                else None
                            ),
                        )
                    )
    return citas


def patrones() -> dict:
    """Las expresiones regulares y constantes del extractor, para el sitio web.

    ``docs/verifica.js`` las compila tal cual (cambiando ``(?P<`` por ``(?<``), de
    modo que el navegador y Python reconocen exactamente las mismas citas.
    """
    nombres = [
        "ANCLA",
        "ANCLA_SINGULAR",
        "INSTITUCION",
        "HASTA_ESTADO",
        "ESTATUTOS",
        "EN_LISTA",
        "SIGUE_NOMBRE",
        "NO_AJENA",
        "AJENA",
        "ANIO_LEY",
        "LEY_PEGADA",
        "LEY_VIEJA",
        "LEY_CALIFICADA",
        "CON_LETRA",
        "MILES",
        "ANCLA_NUMERAL",
        "CON_PALABRAS",
        "ANCLA_PALABRAS",
        "ETIQUETA",
        "ETIQUETA_SIN_GUION",
        "ETIQUETA_PUNTO",
        "LETRA_SUELTA",
        "RANGO",
        "SEPARADOR",
        "CONTINUA",
        "DET_PARRAFO",
        "DET_APARTADO",
        "DET_FRACCION",
        "DET_DE_FRACCION",
        "DET_INCISO",
        "DET_NUMERAL",
        "DET_MAS_FRACCIONES",
        "DEMAS",
        "PREVIO",
        "PREVIO_LISTA",
        "CORTE",
        "ES_DE_ANTES",
        "LEY_CONSTITUCIONAL",
        "LEY_DE",
        "LEY_ESTA",
        "LEY_ANTERIOR",
        "LEY_SOLA",
        "OTRO_ANIO",
        "LOCAL",
        "NOMBRE_GENERICO",
        "HASTA_ENTIDAD",
        "ABREV_DESCONOCIDA",
        "NO_ES_LEY",
        "CALIFICA",
        "HUECO",
        "EN_SU",
        "TRANSITORIO",
        "BARE_CONSTITUCIONAL",
        "ROTULO_ANTES",
        "ROTULO_DESPUES",
        "REFORMA",
    ]
    from .leyes import _TOKEN_ABREV, SOBRA, VACIAS
    from .tesis import constantes_tesis, patrones_tesis

    regex = {n: globals()[n].pattern.replace("(?P<", "(?<") for n in nombres}
    regex["TOKEN_ABREV"] = _TOKEN_ABREV.pattern
    regex["SOBRA"] = SOBRA.pattern
    regex.update(patrones_tesis())
    return {
        "regex": regex,
        "sufijos": SUFIJOS,
        "ordinales_fraccion": _ORD_VALOR,
        "numeros_letra": _NUM_LETRA,
        "ordinales": _ORDINAL,
        "cientos": _CIENTOS.split("|"),
        "conectores": sorted(_CONECTORES),
        "letras": _LETRAS,
        "vacias": sorted(VACIAS),
        "tesis": constantes_tesis(),
    }
