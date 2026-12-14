"""Genera evaluacion/casos.json, el conjunto de prueba.

Cada caso es un texto con las citas que contiene, anotadas a mano: ley (slug de
leyes-mx, o None si la ley no está en el corpus o no se puede saber), artículo,
fracción y el estado esperado en la fecha del caso.

* ``real``: frases tomadas tal cual de leyes vigentes de leyes-mx que citan otra
  ley (se indica el archivo). Son citas que escribió el legislador, incluidos
  sus errores: el CFF vigente todavía remite a artículos de la LISR que se
  derogaron el 13-11-2026.
* ``escrito``: párrafos al estilo de demandas, dictámenes y contratos, con citas
  a artículos reales, correctas y erróneas, y con fechas distintas.
* ``reservado``: 24 frases de leyes-mx elegidas al azar después de escribir el
  extractor, que no se usaron para ajustarlo. Es la medida más honesta.
* ``reservado2``: otras 20 frases al azar, sacadas después de los últimos
  ajustes y medidas sin tocar el código. Es la cifra que se reporta como final.
* ``negativo``: textos sin citas a leyes (números, cláusulas de contrato), para
  medir falsos positivos.

Los estados esperados se comprobaron contra los archivos de leyes-mx con un
script independiente (git show + expresiones regulares, sin el código de
verifica-citas) y, donde no coincidían, revisando el texto a mano.

    uv run python evaluacion/generar_casos.py
"""

from __future__ import annotations

import json
from pathlib import Path

V, R, D, N, F, S = "vigente", "reformado", "derogado", "no_existe", "no_cubierta", "sin_ley"


def caso(id, categoria, texto, esperado, fecha=None, fuente=None, ley=None, nota=None):
    c = {"id": id, "categoria": categoria, "fecha": fecha, "texto": texto}
    if fuente:
        c["fuente"] = fuente
    if ley:
        c["ley_por_omision"] = ley
    if nota:
        c["nota"] = nota
    c["esperado"] = [
        {"ley": e[0], "articulo": e[1], "fraccion": e[2], "estado": e[3]} for e in esperado
    ]
    return c


CASOS = [
    # ------------------------------------------------------------------ reales
    caso(
        "real-01",
        "real",
        "éstas deberán realizarse conforme a los requisitos previstos en la Norma Oficial Mexicana a que se refiere el artículo 49 del Código de Comercio, y",
        [("ccom", "49", None, V)],
        fuente="leyes/lfpa.md",
    ),
    caso(
        "real-02",
        "real",
        "o bien, mediante fideicomiso de garantía en que no se hubiere convenido el procedimiento previsto en el artículo 403 de la Ley General de Títulos y Operaciones de Crédito.",
        [("lgtoc", "403", None, V)],
        fuente="leyes/ccom.md",
    ),
    caso(
        "real-03",
        "real",
        "deberán cumplir con la obligación prevista en el artículo 113-C, fracción I de la Ley del Impuesto sobre la Renta, en los términos señalados por el Servicio de Administración Tributaria",
        [("lisr", "113-c", "I", V)],
        fuente="leyes/cff.md",
    ),
    caso(
        "real-04",
        "real",
        "Cuando el contribuyente hubiere interpuesto en tiempo y forma los recursos de inconformidad establecidos en los artículos 294 de la Ley del Seguro Social y 52 de la Ley del Instituto del Fondo Nacional de la Vivienda para los Trabajadores,",
        [(None, "294", None, F), (None, "52", None, F)],
        fuente="leyes/cff.md",
    ),
    caso(
        "real-05",
        "real",
        "bastará que la autoridad jurisdiccional funde y motive su resolución en preceptos legales, su interpretación o principios jurídicos, de acuerdo con los artículos 14 y 16 de la Constitución Política de los Estados Unidos Mexicanos.",
        [("cpeum", "14", None, V), ("cpeum", "16", None, V)],
        fuente="leyes/cnpcf.md",
    ),
    caso(
        "real-06",
        "real",
        "falsas o actos jurídicos simulados, de conformidad con lo dispuesto en el artículo 113 Bis del Código Fiscal de la Federación, exclusivamente cuando las cifras",
        [("cff", "113-bis", None, V)],
        fuente="leyes/cnpp.md",
    ),
    caso(
        "real-07",
        "real",
        "Defraudación fiscal y su equiparable, de conformidad con lo dispuesto en los artículos 108 y 109, cuando el monto de lo defraudado supere 3 veces lo dispuesto en la fracción III del artículo 108 del Código Fiscal de la Federación, exclusivamente cuando sean calificados, y",
        [(None, "108", None, S), (None, "109", None, S), ("cff", "108", "III", V)],
        fuente="leyes/cnpp.md",
        nota="Los artículos 108 y 109 son del CFF por el encabezado de la lista, que no está en la frase; sin él, lo correcto es no adivinar.",
    ),
    caso(
        "real-08",
        "real",
        "y el segundo párrafo de la fracción VII del artículo 27 constitucional;",
        [("cpeum", "27", "VII", V)],
        fuente="leyes/lagra.md",
    ),
    caso(
        "real-09",
        "real",
        "se procederá a la notificación a que se refiere el tercer párrafo de la fracción II del artículo 107 de la Constitución Política de los Estados Unidos Mexicanos.",
        [("cpeum", "107", "II", V)],
        fuente="leyes/lamp.md",
    ),
    caso(
        "real-10",
        "real",
        "destierro, extradición, desaparición forzada de personas o alguno de los prohibidos por el artículo 22 de la Constitución Política de los Estados Unidos Mexicanos, así como la incorporación forzosa",
        [("cpeum", "22", None, V)],
        fuente="leyes/lamp.md",
    ),
    caso(
        "real-11",
        "real",
        "Petróleos Mexicanos cuenta con un régimen especial de remuneraciones distinto del previsto en el artículo 127 constitucional.",
        [("cpeum", "127", None, V)],
        fuente="leyes/lepepm.md",
    ),
    caso(
        "real-12",
        "real",
        "En términos de lo dispuesto en el artículo 25, párrafo quinto, de la Constitución Política de los Estados Unidos Mexicanos, Petróleos Mexicanos cuenta con un régimen especial",
        [("cpeum", "25", None, V)],
        fuente="leyes/lepepm.md",
    ),
    caso(
        "real-13",
        "real",
        "La Comisión deberá emitir Disposiciones Regulatorias que detallen los criterios y supuestos en los que se presentará querella por el delito previsto en el artículo 254 Bis del Código Penal Federal ante la Fiscalía General de la República.",
        [("cpf", "254-bis", None, V)],
        fuente="leyes/lfce.md",
    ),
    caso(
        "real-14",
        "real",
        "La presente Ley, reglamentaria del artículo 28 constitucional, tiene por objeto la salvaguarda y promoción del acervo cultural de la Nación;",
        [("cpeum", "28", None, V)],
        fuente="leyes/lfda.md",
    ),
    caso(
        "real-15",
        "real",
        "La orden de verificación a que se refiere el artículo 65 de la Ley Federal de Procedimiento Administrativo deberá ser exhibida y entregada en original a la persona con quien se entienda la diligencia.",
        [("lfpa", "65", None, V)],
        fuente="leyes/lfpc.md",
    ),
    caso(
        "real-16",
        "real",
        "El monto de la reparación del daño a la que se refiere el artículo 30 del Código Penal Federal, en ningún caso podrá ser inferior al cuarenta por ciento del precio de venta al público",
        [("cpf", "30", None, V)],
        fuente="leyes/lfppi.md",
    ),
    caso(
        "real-17",
        "real",
        "La presente Ley es reglamentaria de los artículos 25, párrafo quinto, 27, párrafos cuarto y sexto y 28, párrafo cuarto, de la Constitución Política de los Estados Unidos Mexicanos, y tiene por objeto regular la Exploración y la Explotación de Recursos Geotérmicos",
        [("cpeum", "25", None, V), ("cpeum", "27", None, V), ("cpeum", "28", None, V)],
        fuente="leyes/lgeo.md",
    ),
    caso(
        "real-18",
        "real",
        "Entidades de fiscalización superior de las entidades federativas: Los órganos a los que hacen referencian el sexto párrafo de la fracción segunda del artículo 116 y el sexto párrafo de la fracción II del Apartado A del artículo 122, de la Constitución Política de los Estados Unidos Mexicanos;",
        [("cpeum", "116", "II", V), ("cpeum", "122", "II", V)],
        fuente="leyes/lgra.md",
    ),
    caso(
        "real-19",
        "real",
        "debiendo coincidir éste último con lo que al efecto establece el artículo 11 del Código Fiscal de la Federación.",
        [("cff", "11", None, V)],
        fuente="leyes/lgsm.md",
    ),
    caso(
        "real-20",
        "real",
        "sólo se entenderá que se realizaron esfuerzos razonables por parte de la institución fiduciaria cuando se observe el procedimiento de notificación previsto en el artículo 1070 del Código de Comercio.",
        [("ccom", "1070", None, V)],
        fuente="leyes/lgtoc.md",
    ),
    caso(
        "real-21",
        "real",
        "De conformidad con lo dispuesto por la fracción I del artículo 27 de la Constitución Política de los Estados Unidos Mexicanos, las sociedades mexicanas con cláusula de exclusión de extranjeros",
        [("cpeum", "27", "I", V)],
        fuente="leyes/lie.md",
    ),
    caso(
        "real-22",
        "real",
        "con motivo de las revisiones que se practiquen en términos de lo dispuesto por el artículo 42 y demás aplicables del Código Fiscal de la Federación respecto al cumplimiento del pago de los derechos",
        [("cff", "42", None, V)],
        fuente="leyes/lih.md",
    ),
    caso(
        "real-23",
        "real",
        "Para los efectos de este artículo, la publicación de la información en materia fiscal constituye una excepción a lo previsto en el artículo 69 del Código Fiscal de la Federación.",
        [("cff", "69", None, V)],
        fuente="leyes/lih.md",
    ),
    caso(
        "real-24",
        "real",
        "alguna omisión o irregularidad de cualquiera de los elementos de validez del acto administrativo establecidos en las fracciones I a X del artículo 3 de la Ley Federal de Procedimiento Administrativo;",
        [
            ("lfpa", "3", r, V)
            for r in ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X"]
        ],
        fuente="leyes/lmin.md",
    ),
    caso(
        "real-25",
        "real",
        "así como en los previstos en el artículo 29 constitucional;",
        [("cpeum", "29", None, V)],
        fuente="leyes/loapf.md",
    ),
    caso(
        "real-26",
        "real",
        "La presente Ley es reglamentaria de los artículos 25, párrafo tercero; 27, párrafos sexto y séptimo; 28, párrafo cuarto, de la Constitución Política de los Estados Unidos Mexicanos, es de orden público",
        [("cpeum", "25", None, V), ("cpeum", "27", None, V), ("cpeum", "28", None, V)],
        fuente="leyes/lpte.md",
    ),
    caso(
        "real-27",
        "real",
        "para la atención de las quejas de las personas físicas y morales usuarias del Suministro Básico y comprendidas en el artículo 2 de la Ley Federal de Protección al Consumidor,",
        [("lfpc", "2", None, V)],
        fuente="leyes/lse.md",
    ),
    caso(
        "real-28",
        "real",
        "las que obliga la ley para la deducción en inversiones en activo fijo, y a las que se refiere el artículo 59 de la Ley del Impuesto sobre la Renta.",
        [("lisr", "59", None, D)],
        fuente="leyes/cff.md",
        nota="Error real del legislador: el CFF remite al artículo 59 de la LISR, derogado el 13-11-2026.",
    ),
    caso(
        "real-29",
        "real",
        "No presentar los avisos de incorporación o desincorporación al régimen opcional para grupos de sociedades en términos de los artículos 66, cuarto párrafo y 68, quinto párrafo, de la Ley del Impuesto sobre la Renta o presentarlos en forma extemporánea.",
        [("lisr", "66", None, D), ("lisr", "68", None, D)],
        fuente="leyes/cff.md",
        nota="Error real: remite a artículos de la LISR derogados el 13-11-2026.",
    ),
    caso(
        "real-30",
        "real",
        "Cuando se trate de recibos de donativos que no correspondan a donativos deducibles sin contar con la autorización para recibir donativos deducibles a que se refieren los artículos 79, 82, 83 y 84 de la Ley del Impuesto sobre la Renta",
        [
            ("lisr", "79", None, V),
            ("lisr", "82", None, V),
            ("lisr", "83", None, V),
            ("lisr", "84", None, D),
        ],
        fuente="leyes/cff.md",
        nota="Error real: el artículo 84 de la LISR está derogado desde 2020.",
    ),
    caso(
        "real-31",
        "real",
        "Para proceder penalmente en los casos a que se refiere el artículo 115 bis del Código Fiscal de la Federación, en los términos de este Decreto",
        [("cff", "115-bis", None, D)],
        fuente="leyes/cpf.md (transitorio de un decreto)",
    ),
    caso(
        "real-32",
        "real",
        "de la entrada en vigor del presente Decreto, el Pleno publicará las Disposiciones Regulatorias a que hace referencia el artículo 12, fracción XXII de la Ley Federal de Competencia Económica.",
        [("lfce", "12", "XXII", D)],
        fuente="leyes/cpf.md (transitorio de un decreto)",
    ),
    # ---------------------------------------------------------------- escritos
    caso(
        "esc-01",
        "escrito",
        "Con fundamento en los artículos 14 y 16 constitucionales, así como en el art. 17-A del CFF, solicito se actualicen las contribuciones omitidas.",
        [("cpeum", "14", None, V), ("cpeum", "16", None, V), ("cff", "17-a", None, V)],
    ),
    caso(
        "esc-02",
        "escrito",
        "El despido injustificado previsto en el artículo 48 de la Ley Federal del Trabajo da derecho a la indemnización que establece el artículo 50 del mismo ordenamiento.",
        [("lft", "48", None, V), ("lft", "50", None, V)],
    ),
    caso(
        "esc-03",
        "escrito",
        "Conforme al artículo 15-A de la LFT, la empresa contratante debe cerciorarse de que la contratista cumple con sus obligaciones de seguridad social.",
        [("lft", "15-a", None, D)],
        nota="Error típico: el régimen de subcontratación del art. 15-A se derogó (DOF 23-04-2021).",
    ),
    caso(
        "esc-04",
        "escrito",
        "Conforme al artículo 15-A de la LFT, la empresa contratante debe cerciorarse de que la contratista cumple con sus obligaciones de seguridad social.",
        [("lft", "15-a", None, R)],
        fecha="2021-01-01",
    ),
    caso(
        "esc-05",
        "escrito",
        "La prescripción de las acciones de trabajo se rige por el artículo 1011 de la Ley Federal del Trabajo.",
        [("lft", "1011", None, N)],
        nota="La LFT termina en el artículo 1010.",
    ),
    caso(
        "esc-06",
        "escrito",
        "No son objeto de protección los textos legislativos, según la fracción VIII del art. 14 de la LFDA, ni las ideas en sí mismas (fracción I del mismo artículo).",
        [("lfda", "14", "VIII", V), ("lfda", "14", "I", V)],
        nota="«fracción I del mismo artículo» no lleva número de artículo: es un caso difícil a propósito.",
    ),
    caso(
        "esc-07",
        "escrito",
        "Tampoco lo son los refranes y dichos, en términos del artículo 14, fracción XI, de la Ley Federal del Derecho de Autor.",
        [("lfda", "14", "XI", N)],
        nota="El artículo 14 de la LFDA tiene fracciones I a X.",
    ),
    caso(
        "esc-08",
        "escrito",
        "La jornada se ajusta al artículo 123, apartado A, fracción IV, de la Constitución, que exige un día de descanso por cada seis de trabajo.",
        [("cpeum", "123", "IV", R)],
        fecha="2025-06-01",
        nota="La fracción IV se reformó el 03-03-2026 (jornada de cuarenta horas).",
    ),
    caso(
        "esc-09",
        "escrito",
        "La enajenación está gravada conforme al artículo 1o. de la Ley del Impuesto al Valor Agregado y la tasa del artículo 2o.-A de la LIVA; las cuotas obrero patronales, en el artículo 27 de la Ley del Seguro Social.",
        [(None, "1", None, F), (None, "2-a", None, F), (None, "27", None, F)],
    ),
    caso(
        "esc-10",
        "escrito",
        "El permiso se otorgó con base en el artículo 12 de la Ley de la Industria Eléctrica y el contrato en el artículo 41 de la Ley de Hidrocarburos.",
        [(None, "12", None, F), (None, "41", None, F)],
        nota="Ambas leyes se abrogaron el 18-03-2025.",
    ),
    caso(
        "esc-11",
        "escrito",
        "El aviso de privacidad debía cumplir el artículo 16 de la LFPDPPP.",
        [("lfpdppp", "16", None, F)],
        fecha="2020-01-01",
        nota="En 2020 regía la ley de 2010, que no está en el corpus; la vigente es de 2025.",
    ),
    caso(
        "esc-12",
        "escrito",
        "La autoridad presumió operaciones inexistentes con fundamento en el artículo 69-B del Código Fiscal de la Federación y la transmisión indebida de pérdidas conforme al 69-B Bis del mismo Código.",
        [("cff", "69-b", None, V), ("cff", "69-b-bis", None, V)],
    ),
    caso(
        "esc-13",
        "escrito",
        "Las dependencias deben verificar la opinión de cumplimiento prevista en el artículo 32-D del CFF.",
        [("cff", "32-d", None, V)],
    ),
    caso(
        "esc-14",
        "escrito",
        "La sociedad se rige por los artículos 1o. a 3o. de la LGSM y, para su constitución, por el artículo 89, fracción I, de la Ley General de Sociedades Mercantiles.",
        [
            ("lgsm", "1", None, V),
            ("lgsm", "2", None, V),
            ("lgsm", "3", None, V),
            ("lgsm", "89", "I", V),
        ],
    ),
    caso(
        "esc-15",
        "escrito",
        "El pagaré cumple los requisitos del artículo 170 de la LGTOC y trae aparejada ejecución conforme a la fracción IV del artículo 1391 del Código de Comercio.",
        [("lgtoc", "170", None, V), ("ccom", "1391", "IV", V)],
    ),
    caso(
        "esc-16",
        "escrito",
        "La multa se impuso con base en el art. 70 Bis del CFF.",
        [("cff", "70-bis", None, D)],
    ),
    caso(
        "esc-17",
        "escrito",
        "El grupo de sociedades optó por el régimen del artículo 59 de la LISR.",
        [("lisr", "59", None, R)],
        fecha="2026-06-01",
        nota="Vigente el 01-06-2026; derogado el 13-11-2026.",
    ),
    caso(
        "esc-18",
        "escrito",
        "Los ejidos se rigen por el artículo 27, fracción XX, constitucional, y no existe una fracción XXI del artículo 27 de la Constitución.",
        [("cpeum", "27", "XX", V), ("cpeum", "27", "XXI", N)],
    ),
    caso(
        "esc-19",
        "escrito",
        "En términos del artículo 5 de esta Ley, el plazo es de diez días.",
        [(None, "5", None, S)],
    ),
    caso(
        "esc-20",
        "escrito",
        "En términos del artículo 5 de esta Ley, el plazo es de diez días.",
        [("lfpa", "5", None, V)],
        ley="LFPA",
        nota="Con la ley por omisión, «esta Ley» se resuelve.",
    ),
    caso(
        "esc-21",
        "escrito",
        "El daño moral se reclama conforme al artículo 1916 del Código Civil para el Distrito Federal y, en materia federal, al artículo 1916 del Código Civil Federal.",
        [(None, "1916", None, F), ("ccf", "1916", None, V)],
    ),
    caso(
        "esc-22",
        "escrito",
        "Procede la prisión preventiva oficiosa en los supuestos del artículo 167 del CNPP y del artículo 19 constitucional.",
        [("cnpp", "167", None, V), ("cpeum", "19", None, V)],
    ),
    caso(
        "esc-23",
        "escrito",
        "La demanda de amparo indirecto procede contra normas generales, según el artículo 107, fracción I, de la Ley de Amparo, y el interés legítimo se define en su artículo 5o., fracción I, de la misma ley.",
        [("lamp", "107", "I", V), ("lamp", "5", "I", V)],
    ),
    caso(
        "esc-24",
        "escrito",
        "El monopolio estatal del petróleo estaba en el artículo 28 constitucional.",
        [("cpeum", "28", None, R)],
        fecha="2013-06-01",
    ),
    caso(
        "esc-25",
        "escrito",
        "El hostigamiento y el acoso sexual se definen en el artículo 3o. Bis de la Ley Federal del Trabajo.",
        [("lft", "3-bis", None, V)],
    ),
    caso(
        "esc-26",
        "escrito",
        "El consumidor puede reclamar conforme al artículo 76 Bis de la LFPC.",
        [("lfpc", "76-bis", None, V)],
    ),
    caso(
        "esc-27",
        "escrito",
        "Las partes se someten a los juicios mercantiles regulados por los artículos 1049 y 1050 del Código de Comercio.",
        [("ccom", "1049", None, V), ("ccom", "1050", None, V)],
    ),
    caso(
        "esc-28",
        "escrito",
        "La participación extranjera se ajusta al artículo 4 de la LIE.",
        [("lie", "4", None, V)],
        nota="LIE se resuelve como Ley de Inversión Extranjera, con aviso.",
    ),
    caso(
        "esc-29",
        "escrito",
        "El contribuyente habilitó el buzón tributario del artículo 17-K del CFF, y el CFDI cumple el artículo 29-A, fracción IX, del mismo Código.",
        [("cff", "17-k", None, V), ("cff", "29-a", "IX", V)],
    ),
    caso(
        "esc-30",
        "escrito",
        "Se le imputa el delito del artículo 115 Bis del Código Fiscal de la Federación.",
        [("cff", "115-bis", None, R)],
        fecha="2010-01-01",
        nota="Vigente en 2010; derogado en una versión posterior.",
    ),
    caso(
        "esc-31",
        "escrito",
        "La facultad de comprobación se ejerció conforme al artículo 109 del Reglamento del Código Fiscal de la Federación.",
        [(None, "109", None, F)],
        nota="Los reglamentos no están en el corpus.",
    ),
    caso(
        "esc-32",
        "escrito",
        "La residencia fiscal se determina conforme al artículo 9o. del CFF; las personas morales se definen en el artículo 7 de la LISR.",
        [("cff", "9", None, V), ("lisr", "7", None, V)],
    ),
    caso(
        "esc-33",
        "escrito",
        "Fundo mi petición en el artículo 8o. constitucional y en los artículos 1o., 4o. y 133 de la Constitución Política de los Estados Unidos Mexicanos.",
        [
            ("cpeum", "8", None, V),
            ("cpeum", "1", None, V),
            ("cpeum", "4", None, V),
            ("cpeum", "133", None, V),
        ],
    ),
    caso(
        "esc-34",
        "escrito",
        "La empresa incumplió el artículo 132, fracción XXXIII, de la LFT y el artículo 999 del mismo ordenamiento.",
        [("lft", "132", "XXXIII", V), ("lft", "999", None, V)],
    ),
    # ------------------------------------------------- reservados (muestra al azar)
    # Frases de leyes-mx elegidas al azar (semilla 20261214) DESPUÉS de escribir el
    # extractor y no usadas para ajustarlo. Se anota toda cita que identifique un
    # artículo por su número. La ley por omisión es la de la frase, como haría
    # quien revisa esa ley.
    caso(
        "res-01",
        "reservado",
        "Tratándose de las sesiones de comités, las personas consejeras a que se refieren las fracciones I a la V del artículo 17 de la presente Ley, pueden designar a distintas personas suplentes con nivel mínimo de las dos jerarquías inferiores a la de aquellas.",
        [("lepecfe", "17", r, V) for r in ["I", "II", "III", "IV", "V"]],
        fuente="leyes/lepecfe.md",
        ley="lepecfe",
    ),
    caso(
        "res-02",
        "reservado",
        "Si el fiador viniere a estado de insolvencia, puede el acreedor pedir otro que reúna las cualidades exigidas por el artículo 2802.",
        [("ccf", "2802", None, V)],
        fuente="leyes/ccf.md",
        ley="ccf",
    ),
    caso(
        "res-03",
        "reservado",
        "Los ejidos que decidan adoptar el régimen de comunidad podrán hacerlo con los requisitos de asistencia y votación previstos para la fracción XIII del artículo 23 de esta ley. La asignación parcelaria de los ejidos que opten por la calidad comunal será reconocida como legítima.",
        [("lagra", "23", "XIII", V)],
        fuente="leyes/lagra.md",
        ley="lagra",
    ),
    caso(
        "res-04",
        "reservado",
        "I. Contrabando y su equiparable, de conformidad con lo dispuesto en los artículos 102 y 105, fracciones I y IV, cuando estén a las sanciones previstas en las fracciones II o III, párrafo segundo, del artículo 104, exclusivamente cuando sean calificados;",
        [
            ("cff", "102", None, V),
            ("cff", "105", "I", V),
            ("cff", "105", "IV", V),
            ("cff", "104", "II", V),
            ("cff", "104", "III", V),
        ],
        fuente="leyes/cnpp.md",
        ley="cnpp",
        nota="Son artículos del CFF por el encabezado de la lista, que no está en la frase: con la CNPP por omisión, la ley sale mal.",
    ),
    caso(
        "res-05",
        "reservado",
        "I. El régimen de los ingresos que debe recibir el Estado Mexicano derivados de las actividades de Exploración y Extracción de Hidrocarburos que se realicen a través de las Asignaciones y Contratos a que se refieren el artículo 27, párrafo séptimo, de la Constitución Política de los Estados Unidos Mexicanos y la Ley del Sector Hidrocarburos, así como las Contraprestaciones que se establecerán en los Contratos;",
        [("cpeum", "27", None, V)],
        fuente="leyes/lih.md",
        ley="lih",
    ),
    caso(
        "res-06",
        "reservado",
        "Para efectos de lo anterior, el juez deberá considerar, en caso de que el responsable tenga el carácter de servidor público, además de lo previsto en el artículo 213 de este Código, los elementos del empleo, cargo o comisión que desempeñaba cuando incurrió en el delito.",
        [("cpf", "213", None, V)],
        fuente="leyes/cpf.md",
        ley="cpf",
    ),
    caso(
        "res-07",
        "reservado",
        "d) Cuando obtengan ingresos, por los conceptos a que se refiere este Capítulo, de fuente de riqueza ubicada en el extranjero o provenientes de personas no obligadas a efectuar las retenciones del artículo 96 de esta Ley.",
        [("lisr", "96", None, V)],
        fuente="leyes/lisr.md",
        ley="lisr",
    ),
    caso(
        "res-08",
        "reservado",
        "Además de los supuestos previstos en el párrafo segundo, tampoco será aplicable la reserva a que se refiere este precepto, cuando se trate de investigaciones sobre conductas previstas en los artículos 139, 139 Quáter, y 148 Bis del Código Penal Federal.",
        [("cpf", "139", None, V), ("cpf", "139-quater", None, V), ("cpf", "148-bis", None, V)],
        fuente="leyes/cff.md",
        ley="cff",
    ),
    caso(
        "res-09",
        "reservado",
        "Cuando en el acta de emisión se haya estipulado que los certificados serán reembolsados por sorteos, se seguirá el procedimiento que establece el artículo 222 de esta Ley.",
        [("lgtoc", "222", None, V)],
        fuente="leyes/lgtoc.md",
        ley="lgtoc",
    ),
    caso(
        "res-10",
        "reservado",
        "Si la solicitud divisional no cumple con los requisitos establecidos en este artículo, no se beneficiará de la fecha de presentación de la solicitud inicial de la que pretende derivarse, teniéndose por presentada en la fecha en que fue recibida, siempre y cuando cumpla con el artículo 105 de esta Ley.",
        [("lfppi", "105", None, V)],
        fuente="leyes/lfppi.md",
        ley="lfppi",
    ),
    caso(
        "res-11",
        "reservado",
        "Los derechos reconocidos en este artículo permanecerán vigentes de conformidad con lo previsto en el artículo 122 de esta Ley.",
        [("lfda", "122", None, V)],
        fuente="leyes/lfda.md",
        ley="lfda",
    ),
    caso(
        "res-12",
        "reservado",
        "Si no tuvieren plazo cierto, se aplicará lo prevenido en el artículo 2080, parte primera.",
        [("ccf", "2080", None, V)],
        fuente="leyes/ccf.md",
        ley="ccf",
    ),
    caso(
        "res-13",
        "reservado",
        "IV Bis. De 250 a 5000 Unidades de Medida y Actualización, a la persona empleadora obligada que incumpla con lo dispuesto por la fracción XXXIV del artículo 132 de esta Ley.",
        [("lft", "132", "XXXIV", V)],
        fuente="leyes/lft.md",
        ley="lft",
    ),
    caso(
        "res-14",
        "reservado",
        "XII. Reincidir en las conductas señaladas en el inciso e) de la fracción I, o el inciso g) de la fracción II del artículo 121 del presente ordenamiento;",
        [("lsh", "121", "I", V), ("lsh", "121", "II", V)],
        fuente="leyes/lsh.md",
        ley="lsh",
    ),
    caso(
        "res-15",
        "reservado",
        "Para los efectos de lo dispuesto en el artículo 16-A de este Código, se consideran como mercados reconocidos:",
        [("cff", "16-a", None, V)],
        fuente="leyes/cff.md",
        ley="cff",
    ),
    caso(
        "res-16",
        "reservado",
        "Los salarios de los trabajadores no podrán ser embargados, salvo el caso de pensiones alimenticias decretadas por la autoridad competente en beneficio de las personas señaladas en el artículo 110, fracción V.",
        [("lft", "110", "V", V)],
        fuente="leyes/lft.md",
        ley="lft",
    ),
    caso(
        "res-17",
        "reservado",
        "II. Honorarios y, en general, por la prestación de un servicio profesional, los indicados en el artículo 100 de esta Ley.",
        [("lisr", "100", None, V)],
        fuente="leyes/lisr.md",
        ley="lisr",
    ),
    caso(
        "res-18",
        "reservado",
        "IV. En caso de tener el control efectivo de conformidad con la fracción III o apartado C del artículo 176 de esta Ley, se considerará la participación directa o indirecta que le corresponda al contribuyente de conformidad con las fracciones I y II de este artículo.",
        [("lisr", "176", "III", V)],
        fuente="leyes/lisr.md",
        ley="lisr",
    ),
    caso(
        "res-19",
        "reservado",
        "Las unidades de riego que así lo convengan podrán integrar un distrito de riego. Independientemente de lo anterior, las unidades de riego se podrán asociar libremente entre sí, para los efectos del Artículo 14 de la presente Ley.",
        [("lan", "14", None, V)],
        fuente="leyes/lan.md",
        ley="lan",
    ),
    caso(
        "res-20",
        "reservado",
        "El juez no admitirá pruebas que sean contrarias al derecho o la moral; que se hayan ofrecido extemporáneamente, salvo que se tratare de pruebas supervenientes, en términos del artículo 1390 bis 49; que se refieran a hechos no controvertidos o ajenos a la litis, o bien sobre hechos imposibles o notoriamente inverosímiles.",
        [("ccom", "1390-bis-49", None, V)],
        fuente="leyes/ccom.md",
        ley="ccom",
    ),
    caso(
        "res-21",
        "reservado",
        "En el caso previsto en el artículo 697, si el cónyuge presente entrare como heredero en la posesión provisional, se observará lo que ese artículo dispone.",
        [("ccf", "697", None, V)],
        fuente="leyes/ccf.md",
        ley="ccf",
    ),
    caso(
        "res-22",
        "reservado",
        "III.- Por no haberse admitido la aceptación por intervención de las personas a que se refiere el artículo 92;",
        [("lgtoc", "92", None, V)],
        fuente="leyes/lgtoc.md",
        ley="lgtoc",
    ),
    caso(
        "res-23",
        "reservado",
        "III. El incumplimiento a lo dispuesto en los artículos 91, fracciones I, II, IV, VIII y IX; 102 y 103 de esta Ley, con multa de tres mil quinientas a diecinueve mil quinientas veces el valor diario de la Unidad de Medida y Actualización, y",
        [("lse", "91", r, V) for r in ["I", "II", "IV", "VIII", "IX"]]
        + [("lse", "102", None, V), ("lse", "103", None, V)],
        fuente="leyes/lse.md",
        ley="lse",
    ),
    caso(
        "res-24",
        "reservado",
        "d) No realizar las ofertas al Mercado Eléctrico Mayorista en los términos del artículo 120 de esta Ley o manipular en cualquier forma los precios de energía eléctrica o Productos Asociados;",
        [("lse", "120", None, V)],
        fuente="leyes/lse.md",
        ley="lse",
    ),
    # ---------------------------------- segunda muestra reservada (medición final)
    # Otras 20 frases al azar (semilla 777001), sacadas después de los últimos
    # ajustes al extractor. Se anotaron y se midieron sin cambiar código después.
    caso(
        "res2-01",
        "reservado2",
        "Quince días después de la fecha en que la asamblea general de accionistas haya aprobado el informe a que se refiere el enunciado general del artículo 172, los accionistas podrán solicitar que se publiquen en el sistema electrónico establecido por la Secretaría de Economía los estados financieros, junto con sus notas y el dictamen de los comisarios.",
        [("lgsm", "172", None, V)],
        fuente="leyes/lgsm.md",
        ley="lgsm",
    ),
    caso(
        "res2-02",
        "reservado2",
        "El procedimiento extrajudicial inicia en la fecha en la que la persona deudora entregue bajo protesta de decir verdad al facilitador o conciliador el formato único universal con toda la información precisada en el artículo 833 del presente Código Nacional, acompañado de su reporte especial de crédito emitido por una sociedad de información crediticia con no más de treinta días de antigüedad.",
        [("cnpcf", "833", None, V)],
        fuente="leyes/cnpcf.md",
        ley="cnpcf",
    ),
    caso(
        "res2-03",
        "reservado2",
        "Cuando el contrato de adhesión de un proveedor contenga variaciones respecto del modelo de contrato publicado por la Procuraduría a que se refiere el artículo anterior, el proveedor deberá solicitar su registro en los términos del procedimiento previsto en el artículo 87.",
        [("lfpc", "87", None, V)],
        fuente="leyes/lfpc.md",
        ley="lfpc",
    ),
    caso(
        "res2-04",
        "reservado2",
        "Si a pesar de la notificación prevista por la fracción V del artículo 45, el título fuere negociado en la Bolsa, el que lo adquiera en ésta, durante la vigencia de la orden de suspensión, se reputará de mala fe.",
        [("lgtoc", "45", "V", V)],
        fuente="leyes/lgtoc.md",
        ley="lgtoc",
    ),
    caso(
        "res2-05",
        "reservado2",
        "El plazo previsto en el artículo 65 de esta Ley se suspenderá con el inicio del procedimiento incidental previsto en la fracción I de este artículo, o con la emisión del acuerdo de apertura al que hace referencia la fracción II de este artículo.",
        [("lfce", "65", None, V)],
        fuente="leyes/lfce.md",
        ley="lfce",
    ),
    caso(
        "res2-06",
        "reservado2",
        "IV. De 250 a 5000 Unidades de Medida y Actualización, al patrón que no cumpla con lo dispuesto por la fracción XV del artículo 132;",
        [("lft", "132", "XV", V)],
        fuente="leyes/lft.md",
        ley="lft",
    ),
    caso(
        "res2-07",
        "reservado2",
        "En cumplimiento de lo dispuesto por la fracción I del Artículo 89 de la Constitución Política de los Estados Unidos Mexicanos, y para su debida publicación y observancia, expido el presente Decreto en la Residencia del Poder Ejecutivo Federal, en la Ciudad de México, a veintitrés de febrero de dos mil diecisiete.",
        [("cpeum", "89", "I", V)],
        fuente="leyes/cpeum.md",
        ley="cpeum",
    ),
    caso(
        "res2-08",
        "reservado2",
        "Los Agentes Económicos referidos en este artículo estarán sujetos a lo dispuesto en esta Ley respecto de los actos que no estén expresamente comprendidos dentro de la protección que señala el artículo 28 de la Constitución Política de los Estados Unidos Mexicanos.",
        [("cpeum", "28", None, V)],
        fuente="leyes/lfce.md",
        ley="lfce",
    ),
    caso(
        "res2-09",
        "reservado2",
        "Las acciones para el cobro de las obligaciones, prescribirán en cinco años a partir de la fecha en que se venzan los plazos estipulados para hacer la amortización, o en caso de sorteo, a partir de la fecha en que se publique la lista a que se refiere el artículo 222.",
        [("lgtoc", "222", None, V)],
        fuente="leyes/lgtoc.md",
        ley="lgtoc",
    ),
    caso(
        "res2-10",
        "reservado2",
        "Las partes deberán designar perito o acordar las bases para su designación, cuya responsabilidad será dictaminar, una vez que haya oído a ambas partes, la actualización de los supuestos previstos en los artículos 361 y 362.",
        [("lgtoc", "361", None, V), ("lgtoc", "362", None, V)],
        fuente="leyes/lgtoc.md",
        ley="lgtoc",
    ),
    caso(
        "res2-11",
        "reservado2",
        "I. Homicidio doloso previsto en los artículos 302 en relación al 307, 313, 315, 315 Bis, 320 y 323;",
        [
            ("cpf", "302", None, V),
            ("cpf", "307", None, V),
            ("cpf", "313", None, V),
            ("cpf", "315", None, V),
            ("cpf", "315-bis", None, V),
            ("cpf", "320", None, V),
            ("cpf", "323", None, V),
        ],
        fuente="leyes/cnpp.md",
        ley="cnpp",
        nota="Son artículos del Código Penal Federal por el encabezado de la lista, que no está en la frase.",
    ),
    caso(
        "res2-12",
        "reservado2",
        "XII. 100% para adaptaciones que se realicen a instalaciones que impliquen adiciones o mejoras al activo fijo, siempre que dichas adaptaciones tengan como finalidad facilitar a las personas con discapacidad a que se refiere el artículo 186 de esta Ley, el acceso y uso de las instalaciones del contribuyente.",
        [("lisr", "186", None, V)],
        fuente="leyes/lisr.md",
        ley="lisr",
    ),
    caso(
        "res2-13",
        "reservado2",
        "La prenda sin transmisión de posesión constituye un derecho real sobre bienes muebles que tiene por objeto garantizar el cumplimiento de una obligación y su preferencia en el pago, conservando el deudor la posesión de tales bienes, salvo en su caso, lo previsto en el artículo 363 de esta Ley.",
        [("lgtoc", "363", None, V)],
        fuente="leyes/lgtoc.md",
        ley="lgtoc",
    ),
    caso(
        "res2-14",
        "reservado2",
        "II. Los contratos de compraventa de bienes muebles por los cuales el vendedor se reserva la propiedad de los mismos, a que se refiere el artículo 2312; y",
        [("ccf", "2312", None, V)],
        fuente="leyes/ccf.md",
        ley="ccf",
    ),
    caso(
        "res2-15",
        "reservado2",
        "VI. En el caso del artículo 712 de esta Ley, el actuario se constituirá acompañado del trabajador y se cerciorará de que el local designado en autos es aquel en que se prestan o se prestaron los servicios.",
        [("lft", "712", None, V)],
        fuente="leyes/lft.md",
        ley="lft",
    ),
    caso(
        "res2-16",
        "reservado2",
        "En cumplimiento de lo dispuesto por la fracción I del Artículo 89 de la Constitución Política de los Estados Unidos Mexicanos, y para su debida publicación y observancia, expido el presente Decreto en la Residencia del Poder Ejecutivo Federal, en la Ciudad de México, a 7 de junio de 2024.",
        [("cpeum", "89", "I", V)],
        fuente="leyes/cpf.md",
        ley="cpf",
    ),
    caso(
        "res2-17",
        "reservado2",
        "c) Exploración y Extracción de Hidrocarburos, incluyendo la elaboración de los respectivos planes para la evaluación técnica a que se refiere el artículo 72 de esta Ley, así como el abandono;",
        [("lsh", "72", None, V)],
        fuente="leyes/lsh.md",
        ley="lsh",
    ),
    caso(
        "res2-18",
        "reservado2",
        "a) No contar con el dictamen que determine el tipo de hidrocarburo o petrolífero de que se trate, el poder calorífico del gas natural y el octanaje en el caso de gasolina; o el certificado que acredite la correcta operación y funcionamiento de los equipos y programas para llevar los controles volumétricos a que se refiere el artículo 28, fracción I, apartado B de este Código.",
        [("cff", "28", "I", V)],
        fuente="leyes/cff.md",
        ley="cff",
    ),
    caso(
        "res2-19",
        "reservado2",
        "III. No se tendrá la obligación de realizar los pagos provisionales del impuesto sobre la renta a los que se refiere el artículo 14 de esta Ley.",
        [("lisr", "14", None, V)],
        fuente="leyes/lisr.md",
        ley="lisr",
    ),
    caso(
        "res2-20",
        "reservado2",
        "En caso de muerte del trabajador, mientras tanto comparecen a juicio sus beneficiarios, el Tribunal hará la solicitud al Procurador de la Defensa del Trabajo, en los términos y para los efectos a que se refiere el artículo 772 de esta Ley.",
        [("lft", "772", None, V)],
        fuente="leyes/lft.md",
        ley="lft",
    ),
    # --------------------------------------------------------------- negativos
    caso(
        "neg-01",
        "negativo",
        "El artículo publicado el 5 de mayo de 2024 menciona 3 casos y 15 días de salario.",
        [],
    ),
    caso(
        "neg-02",
        "negativo",
        "Conforme al numeral 3 del presente contrato y a la cláusula 5 de los estatutos, el plazo es de 30 días naturales.",
        [],
    ),
    caso(
        "neg-03",
        "negativo",
        "La constitución de la sociedad se otorgó ante el notario 15 de la Ciudad de México, en el año 2019, con un capital de 50,000 pesos.",
        [],
    ),
]


def main() -> None:
    destino = Path(__file__).with_name("casos.json")
    datos = {
        "descripcion": (
            "Conjunto de prueba de verifica-citas. Ver evaluacion/generar_casos.py para la "
            "metodología. Los estados se refieren al corpus de leyes-mx y a la fecha de cada caso "
            "(null = hoy)."
        ),
        "casos": CASOS,
    }
    destino.write_text(json.dumps(datos, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    total = sum(len(c["esperado"]) for c in CASOS)
    print(f"{len(CASOS)} casos, {total} citas esperadas -> {destino}")


if __name__ == "__main__":
    main()
