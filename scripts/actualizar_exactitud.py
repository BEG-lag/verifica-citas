"""Escribe las cifras de docs/exactitud.html desde la evaluación y la medición a ciegas.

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


def pct(a: int, b: int) -> str:
    return f"{round(100 * a / b, 1)}%" if b else "n/a"


def e(t: object) -> str:
    return html.escape(str(t))


def cifras4(m: dict, titulo: str, nota: str) -> list[str]:
    c, t = m["cuentas"], m["tasas"]
    ic_d, ic_e = t["deteccion_ic95_wilson"], t["ley_y_estado_ic95_wilson"]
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


def sin_frase(m: dict, frase: str, anotadas: int) -> tuple[int, int]:
    """Detectadas y esperadas si se quita una frase."""
    perdidas = sum(1 for f in m["fallos"] if f["frase"] == frase and f["tipo"] == "no detectada")
    c = m["cuentas"]
    return c["detectadas"] - (anotadas - perdidas), c["esperadas"] - anotadas


def bloque(reporte: dict, ciega3: dict, ciega4: dict, anotadas4: dict) -> str:
    r3, t3 = ciega3["reservado3"], ciega3["tasas"]
    corr = ciega3["correcciones_posteriores"]
    a4, b4 = ciega4["actual-A"], ciega4["actual-B"]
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
            b4,
            "Las 282 leyes que se agregaron el 18-12-2026",
            f"Otras 75 frases al azar. Una sola frase trae {larga} de las {b4['cuentas']['esperadas']} "
            f"citas y pesa mucho en el resultado; sin ella serían {d} de {n} ({pct(d, n)}). La cifra "
            "oficial es la de arriba, con esa frase incluida. El intervalo supone citas "
            "independientes, así que aquí se queda corto.",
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
        "<h2>Dónde falló la cuarta medición</h2>",
        '<p class="nota">Ninguna corrección cambia la cifra publicada: la muestra ya se usó, y '
        "medir la mejora requiere frases nuevas.</p>",
        '<ul class="fallas">',
    ]
    fallos4 = a4["fallos"] + b4["fallos"]
    for titulo, frases, texto, estado in GRUPOS4:
        n = sum(1 for f in fallos4 if f["frase"] in frases)
        clase = "vigente" if estado == "corregido" else "no_cubierta"
        partes.append(
            f"<li><b>{e(titulo)}</b> <span class='chip reformado'>{n}</span> "
            f"<span class='chip {clase}'>{e(estado)}</span> {e(texto)} "
            f"<small>({', '.join(frases)})</small></li>"
        )
    sueltos = {f["frase"] for f in fallos4} - {x for g in GRUPOS4 for x in g[1]}
    if sueltos:
        raise SystemExit(f"Hay fallos de reservado4 sin grupo: {sorted(sueltos)}")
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


def main() -> None:
    reporte = evaluar(RAIZ / "evaluacion" / "casos.json", Datos(RAIZ / "docs" / "data"))
    ciega3 = json.loads((RAIZ / "evaluacion" / "medicion_ciega_reservado3.json").read_text("utf-8"))
    r4 = RAIZ / "evaluacion" / "reservado4"
    ciega4 = json.loads((r4 / "medicion.json").read_text("utf-8"))
    anotadas4 = json.loads((r4 / "anotaciones.json").read_text("utf-8"))
    texto = PAGINA.read_text("utf-8")
    nuevo = re.sub(
        r"(<!-- exactitud:inicio -->).*?(<!-- exactitud:fin -->)",
        lambda m: m[1] + "\n" + bloque(reporte, ciega3, ciega4, anotadas4) + "\n" + m[2],
        texto,
        flags=re.S,
    )
    PAGINA.write_text(nuevo, encoding="utf-8")
    print(f"{PAGINA.name}: actualizado")


if __name__ == "__main__":
    main()
