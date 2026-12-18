"""Escribe las cifras de docs/exactitud.html desde la evaluación y la medición a ciegas.

    uv run python scripts/actualizar_exactitud.py

Reemplaza lo que hay entre <!-- exactitud:inicio --> y <!-- exactitud:fin -->. La prueba
tests/test_corpus_y_evaluacion.py falla si la página no coincide con lo que calcula la
evaluación y con evaluacion/medicion_ciega_reservado3.json.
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


def pct(a: int, b: int) -> str:
    return f"{round(100 * a / b, 1)}%" if b else "n/a"


def e(t: object) -> str:
    return html.escape(str(t))


def bloque(reporte: dict, ciega3: dict) -> str:
    r3, t3 = ciega3["reservado3"], ciega3["tasas"]
    corr = ciega3["correcciones_posteriores"]
    ic_d, ic_e = t3["deteccion_ic95_wilson"], t3["ley_y_estado_ic95_wilson"]
    frases = re.match(r"(\d+) de (\d+)", t3["frases_con_todas_sus_citas_bien"])
    partes = [
        '<div class="cifras">',
        f'  <div class="cifra"><span class="valor">{t3["deteccion"]}%</span>'
        f'<span class="etiqueta">de las citas detectadas</span>'
        f'<span class="detalle">{r3["detectadas"]} de {r3["esperadas"]} · IC 95% {ic_d[0]} a {ic_d[1]}</span></div>',
        f'  <div class="cifra"><span class="valor">{t3["precision"]}%</span>'
        f'<span class="etiqueta">de precisión</span>'
        f'<span class="detalle">{r3["detectadas"]} de {r3["obtenidas"]} marcas eran citas reales</span></div>',
        f'  <div class="cifra"><span class="valor">{t3["ley_y_estado_correctos"]}%</span>'
        f'<span class="etiqueta">con ley y estado correctos</span>'
        f'<span class="detalle">{r3["estado_correcto"]} de {r3["esperadas"]} · IC 95% {ic_e[0]} a {ic_e[1]}</span></div>',
        f'  <div class="cifra"><span class="valor">{frases[1]} de {frases[2]}</span>'
        f'<span class="etiqueta">frases con todas sus citas bien</span>'
        f'<span class="detalle">las citas se concentran en pocas frases</span></div>',
        "</div>",
        f'<p class="nota">Tercera medición a ciegas: {r3["casos"]} frases al azar y '
        f"{r3['esperadas']} citas, medidas una sola vez el 17-12-2026. Después de medir "
        "aparecieron cinco errores de anotación: corregirlos le suma dos aciertos a la herramienta "
        f"y le quita tres, y ley y estado correctos queda en {corr['ley_y_estado_corregido']}% "
        f"({corr['reservado3_corregido']['estado_correcto']} de {r3['esperadas']}). La cifra "
        "oficial es la medida.</p>",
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
        "<h2>Dónde falló la tercera medición</h2>",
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
    texto = PAGINA.read_text("utf-8")
    nuevo = re.sub(
        r"(<!-- exactitud:inicio -->).*?(<!-- exactitud:fin -->)",
        lambda m: m[1] + "\n" + bloque(reporte, ciega3) + "\n" + m[2],
        texto,
        flags=re.S,
    )
    PAGINA.write_text(nuevo, encoding="utf-8")
    print(f"{PAGINA.name}: actualizado")


if __name__ == "__main__":
    main()
