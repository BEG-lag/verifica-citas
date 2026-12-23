"""Escribe las cifras de docs/exactitud.html y docs/index.html desde las mediciones.

    uv run python scripts/actualizar_exactitud.py

Reemplaza lo que hay entre <!-- exactitud:inicio --> y <!-- exactitud:fin -->. La prueba
tests/test_corpus_y_evaluacion.py falla si la página no coincide con lo que calcula la
evaluación y con las mediciones a ciegas guardadas en evaluacion/.
"""

from __future__ import annotations

import html
import json
import re
from pathlib import Path

from verifica_citas.evaluacion import evaluar
from verifica_citas.verificar import Datos

RAIZ = Path(__file__).resolve().parents[1]
PAGINA = RAIZ / "docs" / "exactitud.html"
INICIO = RAIZ / "docs" / "index.html"
ESTATAL = RAIZ / "docs" / "estatal.html"

CONJUNTOS = {
    "real": ("Reales", "Frases de leyes federales que citan otra ley", "desarrollo"),
    "escrito": ("Redactados", "Estilo demanda, dictamen y contrato, con fechas", "desarrollo"),
    "reservado": (
        "Reservados 1",
        "Frases al azar, usadas después para corregir fallas",
        "desarrollo",
    ),
    "reservado2": ("Reservados 2", "Frases al azar, medidas a ciegas una vez", "a ciegas"),
    "reservado3": (
        "Reservados 3",
        "Frases al azar, medidas a ciegas una vez; después se usaron para corregir fallas",
        "a ciegas",
    ),
    "negativo": ("Negativos", "Números y cláusulas, sin citas", "desarrollo"),
}

# Fallos de la tercera medición agrupados por causa:
# (título, [(caso, tipo de fallo)], texto, estado hoy).
GRUPOS = [
    (
        "Rangos con letra",
        [("res3-34", "no detectada")],
        "«los artículos 87-B a 87-Ñ» no se expande a los artículos intermedios.",
        "corregido",
    ),
    (
        "Listas de reforma separadas por punto y coma",
        [("res3-29", "no detectada")],
        "En «Se reforman los artículos 166; 170, primer y segundo párrafos; 178; …» sólo se "
        "reconocen los primeros.",
        "corregido",
    ),
    (
        "Ley equivocada",
        [
            ("res3-34", "estado"),
            ("res3-30", "estado"),
            ("res3-10", "estado"),
            ("res3-43", "estado"),
        ],
        "Citas a «el presente Decreto», a otra ley que sólo se nombra al final de una lista "
        "larga, o a la Ley del Notariado citada dentro de una nota, se atribuyen a la ley del "
        "archivo. Ya se corrigen: «la presente Ley» entre comillas se atribuye a la ley de la "
        "que se copió el texto y, si antes se nombran varias, se reporta como no verificable.",
        "corregido",
    ),
    (
        "Fracciones que siguen a «con las»",
        [("res3-36", "no detectada")],
        "«381 con las fracciones XI a XV» no se reconoce como cita a esas fracciones.",
        "corregido",
    ),
    (
        "Citas repetidas",
        [("res3-29", "de más"), ("res3-66", "de más")],
        "La anotación cuenta una sola vez un artículo citado dos veces en la frase; el linter lo "
        "reporta cada vez.",
        "no es falla",
    ),
    (
        "«Artículo 14 Transitorio»",
        [("res3-10", "no detectada"), ("res3-43", "no detectada")],
        "Un artículo transitorio citado por número y la palabra «Transitorio» no se reconoce.",
        "corregido",
    ),
    (
        "Rótulos de artículos de decretos",
        [("res3-01", "de más"), ("res3-52", "de más")],
        "«ARTICULO 2o.-» al inicio de un artículo transitorio se toma como cita.",
        "corregido",
    ),
    (
        "Anotación equivocada (el linter tenía razón)",
        [("res3-36", "estado"), ("res3-66", "estado")],
        "CPF 366 y 390 dicen «Derogado.»; se habían anotado vigentes. Ver Correcciones.",
        "no es falla",
    ),
    (
        "Errata del corpus",
        [("res3-20", "estado")],
        "leyes-mx escribe «lV.» en la fracción IV del artículo 539 de la LFT; el linter la da "
        "por inexistente. Se corrige en leyes-mx.",
        "corregido en leyes-mx",
    ),
]


# Fallos de la cuarta medición (versión actual, grupos A y B) agrupados por causa:
# (título, frases, texto, estado hoy).
GRUPOS4 = [
    (
        "Rangos de más de 30 artículos",
        ["res4b-27"],
        "«los artículos … 40 a 84 …» de la Ley de Vías Generales de Comunicación: sólo se "
        "revisaban los dos extremos. Es una sola frase y explica la mayor parte de lo que se "
        "pierde en las leyes nuevas.",
        "corregido",
    ),
    (
        "La fracción va antes del artículo",
        ["res4a-08", "res4a-04", "res4a-26", "res4b-49", "res4b-12", "res4b-52", "res4b-45"],
        "«las fracciones III, V y VI, previstas en el artículo 93» o «la fracción II del Apartado A "
        "del artículo 13»: se reconocía el artículo, pero no todas sus fracciones.",
        "corregido",
    ),
    (
        "Listas con numerales o con una ley ajena en medio",
        ["res4b-25", "res4a-63", "res4b-72"],
        "«15, numeral 9; 22, numeral 2», «17 de la Ley … o 19, fracciones …» y «83 Quat»: la "
        "lista se cortaba antes de terminar.",
        "corregido",
    ),
    (
        "Ley equivocada",
        ["res4a-19", "res4a-74", "res4a-75", "res4b-24", "res4b-03", "res4b-36"],
        "«el citado Código» que se nombró en otra frase, una ley abrogada con el mismo nombre que "
        "la vigente, «la Ley de la materia» y «este Decreto».",
        "pendiente",
    ),
    (
        "Artículo «vigente hasta 2021»",
        ["res4a-31"],
        "Se marca derogado, aunque la frase lo cita como estaba antes de derogarse.",
        "pendiente",
    ),
    (
        "Rótulo que sí era una cita",
        ["res4b-69"],
        "«Artículo 8o. fracción II segundo párrafo: $229,359.26» en una lista de montos.",
        "pendiente",
    ),
    (
        "Citas repetidas",
        ["res4a-18", "res4a-44"],
        "La anotación cuenta una sola vez un artículo citado dos veces en la frase; el linter lo "
        "reporta cada vez.",
        "no es falla",
    ),
]


# Fallos de la quinta medición, sólo leyes nuevas: (título, frases, texto, estado hoy).
GRUPOS5 = [
    (
        "Artículos «del Capítulo…»",
        ["res5-023"],
        "«los artículos 24 a 38, del Capítulo II Bis…»: al no seguir el nombre de una ley, se "
        "descarta la cita completa.",
        "pendiente",
    ),
    (
        "Rangos que terminan en letra o en Bis",
        ["res5-078", "res5-059"],
        "«63 a 70-C» y «22 Bis 6 al 22 Bis 8»: sólo se revisan los extremos.",
        "pendiente",
    ),
    (
        "Listas de fracciones o incisos con otra puntuación",
        ["res5-052", "res5-026", "res5-118", "res5-088", "res5-130", "res5-044"],
        "«las fracciones: III, IV…», «fracciones I, incisos g), j) y p); II…», «19, Apartados A… y "
        "B; 20», «párrafo primero y fracción V; 12» y «32 o 33».",
        "pendiente",
    ),
    (
        "Fracción del mismo artículo nombrada aparte, o Base que no es fracción",
        ["res5-082", "res5-049"],
        "«la fracción II de ese mismo artículo» y «la Base V del artículo 41 de la Constitución».",
        "pendiente",
    ),
    (
        "Artículos dentro del nombre de una ley",
        ["res5-001", "res5-140", "res5-029"],
        "«Ley…, Reglamentaria de la fracción XXI del artículo 73 de la Constitución»: se reconoce "
        "la ley, pero no el artículo constitucional de su nombre.",
        "pendiente",
    ),
    (
        "Ley no reconocida o equivocada",
        [
            "res5-101",
            "res5-113",
            "res5-102",
            "res5-138",
            "res5-009",
            "res5-094",
            "res5-109",
            "res5-139",
            "res5-079",
        ],
        "Nombres anteriores, «la Ley Reglamentaria» a secas, «la presente Ley para…» y leyes que "
        "se nombran en otra frase.",
        "pendiente",
    ),
    (
        "Inciso que sí existe o artículo «vigente hasta 1996»",
        ["res5-015", "res5-137", "res5-017", "res5-108"],
        "Incisos en mayúscula de la LIEPS y de la ley de símbolos patrios que se dan por "
        "inexistentes, y un artículo derogado después de la fecha citada.",
        "pendiente",
    ),
    (
        "Citas repetidas",
        ["res5-090"],
        "La anotación cuenta una sola vez un artículo citado dos veces en la frase.",
        "no es falla",
    ),
]


def pct(a: int, b: int) -> str:
    return f"{round(100 * a / b, 1)}%" if b else "n/a"


def e(t: object) -> str:
    return html.escape(str(t))


def cifras4(m: dict, titulo: str, nota: str) -> list[str]:
    c, t = m["cuentas"], m["tasas"]
    # Desde la quinta, el intervalo remuestrea frases completas: es el que vale.
    ic_d = t.get("deteccion_ic95_por_frase", t["deteccion_ic95_wilson"])
    ic_e = t["ley_y_estado_ic95_wilson"]
    bien = c["frases"] - len({f["frase"] for f in m["fallos"]})
    return [
        f'<h3 class="cifras-titulo">{e(titulo)}</h3>',
        '<div class="cifras">',
        f'  <div class="cifra"><span class="valor">{t["deteccion"]}%</span>'
        f'<span class="etiqueta">de las citas detectadas</span>'
        f'<span class="detalle">{c["detectadas"]} de {c["esperadas"]} · IC 95% {ic_d[0]} a {ic_d[1]}</span></div>',
        f'  <div class="cifra"><span class="valor">{t["precision"]}%</span>'
        f'<span class="etiqueta">de precisión</span>'
        f'<span class="detalle">{c["detectadas"]} de {c["obtenidas"]} marcas eran citas reales</span></div>',
        f'  <div class="cifra"><span class="valor">{t["ley_y_estado_correctos"]}%</span>'
        f'<span class="etiqueta">con ley y estado correctos</span>'
        f'<span class="detalle">{c["estado_correcto"]} de {c["esperadas"]} · IC 95% {ic_e[0]} a {ic_e[1]}</span></div>',
        f'  <div class="cifra"><span class="valor">{bien} de {c["frases"]}</span>'
        f'<span class="etiqueta">frases sin ningún error</span>'
        f'<span class="detalle">las citas se concentran en pocas frases</span></div>',
        "</div>",
        f'<p class="nota">{nota}</p>',
    ]


def lista(fallos: list[dict], grupos: list[tuple]) -> list[str]:
    """Los fallos agrupados por causa; falla si alguno no tiene grupo."""
    salida = []
    for titulo, frases, texto, estado in grupos:
        n = sum(1 for f in fallos if f["frase"] in frases)
        clase = "vigente" if estado == "corregido" else "no_cubierta"
        salida.append(
            f"<li><b>{e(titulo)}</b> <span class='chip reformado'>{n}</span> "
            f"<span class='chip {clase}'>{e(estado)}</span> {e(texto)} "
            f"<small>({', '.join(frases)})</small></li>"
        )
    sueltos = {f["frase"] for f in fallos} - {x for g in grupos for x in g[1]}
    if sueltos:
        raise SystemExit(f"Hay fallos sin grupo: {sorted(sueltos)}")
    return salida


def sin_frase(m: dict, frase: str, anotadas: int) -> tuple[int, int]:
    """Detectadas y esperadas si se quita una frase."""
    perdidas = sum(1 for f in m["fallos"] if f["frase"] == frase and f["tipo"] == "no detectada")
    c = m["cuentas"]
    return c["detectadas"] - (anotadas - perdidas), c["esperadas"] - anotadas


def bloque(reporte: dict, ciega3: dict, ciega4: dict, anotadas4: dict, ciega5: dict) -> str:
    r3, t3 = ciega3["reservado3"], ciega3["tasas"]
    corr = ciega3["correcciones_posteriores"]
    a4, b4 = ciega4["actual-A"], ciega4["actual-B"]
    m5, ant5 = ciega5["actual"], ciega5["anterior"]
    larga = len(anotadas4["res4b-27"])
    d, n = sin_frase(b4, "res4b-27", larga)
    partes = [
        *cifras4(
            a4,
            "Las 36 leyes de siempre",
            "Cuarta medición a ciegas, 18-12-2026: 75 frases al azar. Es la cifra comparable con la "
            f"tercera, que dio {t3['deteccion']}% de detección y {t3['ley_y_estado_correctos']}% "
            "con ley y estado. Son frases distintas, así que parte de la diferencia puede ser del "
            "sorteo.",
        ),
        *cifras4(
            m5,
            "Las 282 leyes que se agregaron el 18-12-2026",
            "Quinta medición a ciegas, 18-12-2026: 150 frases al azar que no se miraron al corregir. "
            f"La cuarta había dado {b4['tasas']['deteccion']}% con 75 frases, y una sola traía "
            f"{larga} de las {b4['cuentas']['esperadas']} citas (sin ella, {d} de {n}, {pct(d, n)}). "
            f"Esa misma versión da {ant5['tasas']['deteccion']}% en las frases de la quinta: de la "
            "subida, la mayor parte es del sorteo y unos "
            f"{round(m5['tasas']['deteccion'] - ant5['tasas']['deteccion'], 1)} puntos son de los "
            "arreglos. El intervalo de la detección remuestrea frases completas.",
        ),
        "<h2>Todos los conjuntos</h2>",
        '<div class="tabla"><table>',
        "<thead><tr><th>Conjunto</th><th>Uso</th><th>Casos</th><th>Citas</th>"
        "<th>Detectadas</th><th>Ley y estado</th></tr></thead><tbody>",
    ]
    for clave, cat in reporte["por_categoria"].items():
        nombre, desc, uso = CONJUNTOS[clave]
        partes.append(
            f'<tr class="{"ciega" if uso == "a ciegas" else ""}"><td><b>{e(nombre)}</b>'
            f"<br><small>{e(desc)}</small></td><td>{e(uso)}</td><td>{cat['casos']}</td>"
            f"<td>{cat['esperadas']}</td>"
            f"<td>{cat['detectadas']} ({pct(cat['detectadas'], cat['esperadas'])})</td>"
            f"<td>{cat['estado_correcto']} ({pct(cat['estado_correcto'], cat['esperadas'])})</td></tr>"
        )
    t, c = reporte["tasas"], reporte["cuentas"]
    partes += [
        "</tbody></table></div>",
        f'<p class="nota">En total, {reporte["casos"]} casos y {c["esperadas"]} citas: detección '
        f"{t['deteccion']}%, precisión {t['precision']}%, ley y estado correctos "
        f"{t['estado_correcto']}%. Las cifras de los conjuntos de desarrollo son optimistas: "
        "el extractor se ajustó con ellos. Las de los conjuntos a ciegas son las que valen para "
        "texto nuevo. Los conjuntos a ciegas incluyen las dos correcciones de anotación.</p>",
        "<h2>Dónde falló la quinta medición</h2>",
        '<ul class="fallas">',
    ]
    partes += lista(m5["fallos"], GRUPOS5)
    partes += [
        "</ul>",
        f'<p class="nota">{len(m5["fallos"])} fallos en total. Lista completa en '
        '<a href="https://github.com/BEG-lag/verifica-citas/blob/main/evaluacion/reservado5/'
        'medicion.json">reservado5/medicion.json</a>.</p>',
        "<h2>Dónde falló la cuarta medición</h2>",
        '<p class="nota">Ninguna corrección cambia la cifra publicada: la muestra ya se usó, y '
        "medir la mejora requiere frases nuevas.</p>",
        '<ul class="fallas">',
    ]
    fallos4 = a4["fallos"] + b4["fallos"]
    partes += lista(fallos4, GRUPOS4)
    partes += [
        "</ul>",
        f'<p class="nota">{len(fallos4)} fallos en total. Lista completa en '
        '<a href="https://github.com/BEG-lag/verifica-citas/blob/main/evaluacion/reservado4/'
        'medicion.json">reservado4/medicion.json</a>.</p>',
        "<h2>La tercera medición</h2>",
        f'<p class="nota">{r3["casos"]} frases y {r3["esperadas"]} citas, medidas una sola vez el '
        f"17-12-2026: {t3['deteccion']}% detectadas ({r3['detectadas']}), {t3['precision']}% de "
        f"precisión y {t3['ley_y_estado_correctos']}% con ley y estado correctos "
        f"({r3['estado_correcto']}). Después aparecieron cinco errores de anotación; corregidos, "
        f"ley y estado queda en {corr['ley_y_estado_corregido']}%.</p>",
        '<p class="nota">Las fallas se corrigieron después de medir, salvo las que se indican. '
        "La cifra oficial no cambia: la muestra ya se usó, y medir la mejora requiere frases "
        "nuevas. La fila «Reservados 3» de la tabla sí refleja el código actual.</p>",
        '<ul class="fallas">',
    ]
    fallos = ciega3["fallos"]
    for titulo, claves, texto, estado in GRUPOS:
        n = sum(1 for f in fallos if (f["caso"], f["tipo"]) in claves)
        ids = ", ".join(dict.fromkeys(c for c, _ in claves))
        corregido = estado.startswith("corregido") and "parte" not in estado
        partes.append(
            f"<li><b>{e(titulo)}</b> <span class='chip reformado'>{n}</span> "
            f"<span class='chip {'vigente' if corregido else 'no_cubierta'}'>{e(estado)}</span> "
            f"{e(texto)} <small>({ids})</small></li>"
        )
    total_grupos = sum(1 for f in fallos if any((f["caso"], f["tipo"]) in g[1] for g in GRUPOS))
    if total_grupos != len(fallos):
        raise SystemExit(f"Hay fallos sin grupo: {total_grupos} de {len(fallos)}")
    partes += [
        "</ul>",
        f'<p class="nota">{len(fallos)} fallos en total: '
        f"{sum(1 for f in fallos if f['tipo'] == 'no detectada')} citas no detectadas, "
        f"{sum(1 for f in fallos if f['tipo'] == 'estado')} con ley o estado equivocados y "
        f"{sum(1 for f in fallos if f['tipo'] == 'de más')} marcas de más. Lista completa en "
        '<a href="https://github.com/BEG-lag/verifica-citas/blob/main/evaluacion/'
        'medicion_ciega_reservado3.json">medicion_ciega_reservado3.json</a>.</p>',
    ]
    return "\n".join(partes)


def fragmentos(catalogo: dict) -> dict[str, list[int]]:
    """La prueba con 160 fragmentos, separada: [citas, detectadas, con estado correcto]."""
    carpeta = RAIZ / "evaluacion" / "ciega-2026-12-22"
    casos = json.loads((carpeta / "casos_corregidos.json").read_text("utf-8"))["casos"]
    salida = json.loads((carpeta / "salida.json").read_text("utf-8"))
    tipos = {x["slug"]: x["tipo"] for x in catalogo["leyes"]}
    cuentas = {"ley": [0, 0, 0], "estatal": [0, 0, 0], "otras": [0, 0, 0]}
    for caso in casos:
        for esperada in caso["esperado"]:
            cuenta = cuentas[tipos.get(esperada["ley"], "otras")]
            cuenta[0] += 1
            halladas = [
                x for x in salida[caso["id"]] if x["articulo"] == str(esperada["articulo"]).lower()
            ]
            if not halladas:
                continue
            cuenta[1] += 1
            # La que mejor coincide: misma ley y, si se puede, misma fracción.
            mejor = max(
                halladas,
                key=lambda x: (
                    x["ley"] == esperada["ley"],
                    x["fraccion"] == esperada["fraccion"],
                ),
            )
            cuenta[2] += mejor["estado"] == esperada["estado"]
    return cuentas


def portada(catalogo: dict, ciega4: dict, ciega5: dict) -> str:
    """Los tres datos que van arriba del verificador federal."""
    leyes = [x for x in catalogo["leyes"] if x["tipo"] == "ley"]
    reglamentos = sum(x["tipo"] == "reglamento" for x in catalogo["leyes"])
    con_historial = sum(ley["versiones"] > 1 for ley in leyes)
    a, b = ciega4["actual-A"]["tasas"], ciega5["actual"]["tasas"]
    return f"""    <ul class="datos">
      <li><a href="#exactitud"><b>{a["deteccion"]}% y {b["deteccion"]}%</b> de las citas detectadas, en dos pruebas a ciegas</a></li>
      <li><b>{len(leyes)} leyes federales</b>, {con_historial} con versiones anteriores, y {reglamentos} reglamentos</li>
      <li><b>Tu texto no sale de tu navegador.</b> La página bloquea cualquier envío a otro sitio</li>
    </ul>"""


def portada_estatal(catalogo: dict) -> str:
    estatales = [x for x in catalogo["leyes"] if x["tipo"] == "estatal"]
    estados = {x["estado"] for x in estatales}
    return f"""    <ul class="datos">
      <li><a href="#leyes"><b>{len(estatales)} textos de {len(estados)} estados</b>, sólo con su versión más reciente</a></li>
      <li><a href="#exactitud"><b>En prueba.</b> Medido con pocas citas: aún no hay una cifra confiable de exactitud</a></li>
      <li><b>Tu texto no sale de tu navegador.</b> La página bloquea cualquier envío a otro sitio</li>
    </ul>"""


def exacta_estatal(catalogo: dict) -> str:
    citas, detectadas, correctas = fragmentos(catalogo)["estatal"]
    return f"""    <p>Todavía no lo sabemos bien. En una prueba con fragmentos redactados por una IA que no vio el programa había {citas} citas a leyes estatales: detectó {detectadas} y dio la etiqueta correcta en {correctas}. Son pocas y no son escritos reales, así que no prometemos un porcentaje. Las cifras del verificador federal no aplican a éste.</p>
    <p>Esa prueba compara contra el texto del archivo. No mide si ese texto está al día. Lo que no marca no está comprobado. <a href="https://github.com/BEG-lag/verifica-citas/tree/main/evaluacion/ciega-2026-12-22">Método y casos →</a></p>"""


def exacta(catalogo: dict, ciega4: dict, ciega5: dict) -> str:
    """Las dos mediciones de referencia, en palabras de quien va a usar la herramienta."""
    citas, detectadas, correctas = fragmentos(catalogo)["ley"]
    filas = []
    for titulo, m in (
        ("En las 36 leyes con las que empezó", ciega4["actual-A"]),
        ("En las otras 282 leyes", ciega5["actual"]),
    ):
        c, t = m["cuentas"], m["tasas"]
        filas.append(
            f'<div class="cifra"><span class="etiqueta">{e(titulo)}</span>'
            f'<span class="valor">{t["deteccion"]}%</span>'
            f'<span class="etiqueta">de las citas detectadas ({c["detectadas"]} de {c["esperadas"]})</span>'
            f'<span class="detalle">{t["ley_y_estado_correctos"]}% con la ley y la etiqueta correctas · '
            f"{t['precision']}% de lo que marca sí es una cita</span></div>"
        )
    cifras = "\n      ".join(filas)
    return f"""    <p>Ninguna revisión automática encuentra todo, así que aquí está medido. Se tomaron frases al azar que el programa nunca había visto, se anotaron antes de correrlo y se midió una sola vez. Las cifras se publican como salieron.</p>
    <div class="cifras">
      {cifras}
    </div>
    <p>Esas frases salen de leyes. En 160 fragmentos con estilo de demanda, contrato o escritura, redactados por una IA que no vio el programa, había {citas} citas a leyes federales: detectó {detectadas} y dio la etiqueta correcta en {correctas} ({100 * correctas / citas:.1f}%). Los reglamentos todavía no se han medido. Úsala como segunda lectura, no como la última: lo que no marca no está comprobado. <a href="exactitud.html">Método, intervalos y lista de fallas →</a></p>"""


def entre(texto: str, marca: str, contenido: str) -> str:
    nuevo, n = re.subn(
        rf"(<!-- {marca}:inicio -->).*?([ ]*<!-- {marca}:fin -->)",
        lambda m: f"{m[1]}\n{contenido}\n{m[2]}",
        texto,
        flags=re.S,
    )
    if n != 1:
        raise SystemExit(f"Falta la marca {marca}")
    return nuevo


def main() -> None:
    reporte = evaluar(RAIZ / "evaluacion" / "casos.json", Datos(RAIZ / "docs" / "data"))
    ciega3 = json.loads((RAIZ / "evaluacion" / "medicion_ciega_reservado3.json").read_text("utf-8"))
    r4 = RAIZ / "evaluacion" / "reservado4"
    ciega5 = json.loads((RAIZ / "evaluacion" / "reservado5" / "medicion.json").read_text("utf-8"))
    ciega4 = json.loads((r4 / "medicion.json").read_text("utf-8"))
    anotadas4 = json.loads((r4 / "anotaciones.json").read_text("utf-8"))
    texto = PAGINA.read_text("utf-8")
    nuevo = re.sub(
        r"(<!-- exactitud:inicio -->).*?(<!-- exactitud:fin -->)",
        lambda m: m[1] + "\n" + bloque(reporte, ciega3, ciega4, anotadas4, ciega5) + "\n" + m[2],
        texto,
        flags=re.S,
    )
    PAGINA.write_text(nuevo, encoding="utf-8")
    print(f"{PAGINA.name}: actualizado")
    catalogo = json.loads((RAIZ / "docs" / "data" / "catalogo.json").read_text("utf-8"))
    inicio = INICIO.read_text("utf-8")
    inicio = entre(inicio, "portada", portada(catalogo, ciega4, ciega5))
    inicio = entre(inicio, "exacta", exacta(catalogo, ciega4, ciega5))
    INICIO.write_text(inicio, encoding="utf-8")
    print(f"{INICIO.name}: actualizado")
    estatal = ESTATAL.read_text("utf-8")
    estatal = entre(estatal, "portada", portada_estatal(catalogo))
    estatal = entre(estatal, "exacta", exacta_estatal(catalogo))
    ESTATAL.write_text(estatal, encoding="utf-8")
    print(f"{ESTATAL.name}: actualizado")


if __name__ == "__main__":
    main()
