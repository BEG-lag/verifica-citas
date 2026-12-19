"""Escribe las cifras de la evaluación en README.md y README.es.md.

    uv run python scripts/actualizar_readme.py

Reemplaza lo que hay entre <!-- evaluacion:inicio --> y <!-- evaluacion:fin -->.
La prueba tests/test_corpus_y_evaluacion.py falla si las cifras no coinciden con
lo que calcula la evaluación, así que el README no puede quedarse viejo.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from verifica_citas.evaluacion import evaluar
from verifica_citas.verificar import Datos

RAIZ = Path(__file__).resolve().parents[1]

NOMBRES = {
    "en": {
        "real": "Real: sentences from federal laws that cite another law",
        "escrito": "Drafted: brief, opinion and contract style, with dates",
        "reservado": "Held out 1: random sentences, used later to fix bugs",
        "reservado2": "Held out 2: random sentences, measured blind once",
        "reservado3": "Held out 3: random sentences, measured blind once, then used to fix bugs",
        "negativo": "Negative: numbers and contract clauses, no citations",
    },
    "es": {
        "real": "Reales: frases de leyes federales que citan otra ley",
        "escrito": "Redactados: estilo demanda, dictamen y contrato, con fechas",
        "reservado": "Reservados 1: frases al azar, usadas después para corregir fallas",
        "reservado2": "Reservados 2: frases al azar, medidas a ciegas una vez",
        "reservado3": "Reservados 3: frases al azar, medidas a ciegas una vez y usadas después para corregir fallas",
        "negativo": "Negativos: números y cláusulas, sin citas",
    },
}


def pct(a: int, b: int) -> str:
    return f"{round(100 * a / b, 1)}%" if b else "n/a"


def cifras(catalogo: dict, ciega4: dict, ciega5: dict, idioma: str) -> str:
    """La tabla de arriba del README: qué tan exacta es, sin buscarlo."""
    leyes = [x for x in catalogo["leyes"] if x["tipo"] == "ley"]
    reglamentos = sum(x["tipo"] == "reglamento" for x in catalogo["leyes"])
    estatales = sum(x["tipo"] == "estatal" for x in catalogo["leyes"])
    con, total = sum(ley["versiones"] > 1 for ley in leyes), len(leyes)
    a, b = ciega4["actual-A"]["tasas"], ciega5["actual"]["tasas"]
    if idioma == "en":
        return "\n".join(
            [
                f"| Measured blind, on random sentences | First 36 laws | Other {total - 36} laws |",
                "| --- | ---: | ---: |",
                f"| Citations it finds | **{a['deteccion']}%** | **{b['deteccion']}%** |",
                f"| With the right law and status | {a['ley_y_estado_correctos']}% | {b['ley_y_estado_correctos']}% |",
                f"| Of what it flags, how much is a real citation | {a['precision']}% | {b['precision']}% |",
                "",
                f"It knows **{total} federal laws**, {con} of them with earlier versions, {reglamentos} regulations and {estatales} codes and laws of the 32 states; the last two were added later and are not yet measured. What it does not "
                "flag has not been verified: use it as a second read, not as the last one. "
                "[Method and known failures](https://beg-lag.github.io/verifica-citas/exactitud.html).",
            ]
        )
    return "\n".join(
        [
            f"| Medido a ciegas, con frases al azar | Primeras 36 leyes | Otras {total - 36} leyes |",
            "| --- | ---: | ---: |",
            f"| Citas que encuentra | **{a['deteccion']}%** | **{b['deteccion']}%** |",
            f"| Con la ley y el estado correctos | {a['ley_y_estado_correctos']}% | {b['ley_y_estado_correctos']}% |",
            f"| De lo que marca, cuánto sí es una cita | {a['precision']}% | {b['precision']}% |",
            "",
            f"Conoce **{total} leyes federales**, {con} con versiones anteriores, {reglamentos} reglamentos y {estatales} códigos y leyes de los 32 estados; estos dos últimos se agregaron después y todavía no se miden. Lo que no marca no "
            "está comprobado: úsala como segunda lectura, no como la última. "
            "[Método y fallas conocidas](https://beg-lag.github.io/verifica-citas/exactitud.html).",
        ]
    )


def bloque(
    reporte: dict, ciega: dict, ciega3: dict, ciega4: dict, ciega5: dict, idioma: str
) -> str:
    t, c = reporte["tasas"], reporte["cuentas"]
    n = NOMBRES[idioma]
    if idioma == "en":
        cab = "| Set | Cases | Expected citations | Detected | Right law and status |"
    else:
        cab = "| Conjunto | Casos | Citas esperadas | Detectadas | Ley y estado correctos |"
    filas = [cab, "| --- | ---: | ---: | ---: | ---: |"]
    for clave, cat in reporte["por_categoria"].items():
        filas.append(
            f"| {n[clave]} | {cat['casos']} | {cat['esperadas']} | "
            f"{cat['detectadas']} ({pct(cat['detectadas'], cat['esperadas'])}) | "
            f"{cat['estado_correcto']} ({pct(cat['estado_correcto'], cat['esperadas'])}) |"
        )
    r2 = ciega["reservado2"]
    r3, t3, k3 = ciega3["reservado3"], ciega3["tasas"], ciega3["correcciones_posteriores"]
    a4, b4, m5 = ciega4["actual-A"], ciega4["actual-B"], ciega5["actual"]
    antes5 = ciega5["anterior"]["tasas"]["deteccion"]

    def g4(m: dict) -> list:
        k, u = m["cuentas"], m["tasas"]
        return [
            k["detectadas"],
            k["esperadas"],
            u["deteccion"],
            *u.get("deteccion_ic95_por_frase", u["deteccion_ic95_wilson"]),
            k["estado_correcto"],
            u["ley_y_estado_correctos"],
            *u["ley_y_estado_ic95_wilson"],
            u["precision"],
        ]

    if idioma == "en":
        plantilla = (
            "**{} of {} detected ({}%, 95% CI {} to {})**, **{} with the right law and status "
            "({}%, 95% CI {} to {})**, precision {}%"
        )
        cuarta = [
            "**Fourth and fifth blind measurements (the reference figures).** The fourth: 150 random sentences and "
            f"{a4['cuentas']['esperadas'] + b4['cuentas']['esperadas']} citations, protocol "
            "published before the draw "
            "([`evaluacion/reservado4/PROTOCOLO.md`](evaluacion/reservado4/PROTOCOLO.md)), measured "
            "once. Annotated separately by two AI agents that never saw the code; they are copies "
            "of one model, so their agreement is weaker evidence than that of two people.",
            "",
            "- The original 36 laws (fourth): " + plantilla.format(*g4(a4)) + ".",
            "- The 282 laws added on 2026-12-18 (fifth, 150 new sentences, two different models "
            "annotating, "
            "[`evaluacion/reservado5/PROTOCOLO.md`](evaluacion/reservado5/PROTOCOLO.md)): "
            + plantilla.format(*g4(m5))
            + f". {m5['tasas']['frases_sin_error']} of 150 sentences had no error. The previous "
            f"version scores {antes5}% on the same sentences.",
            "- The same 282 laws in the fourth: " + plantilla.format(*g4(b4)) + ". One sentence "
            "holds 100 of the 224 citations, and 43 of the 62 misses come from its range "
            "«40 a 84», fixed afterwards.",
            "",
        ]
        resumen = [
            f"**Overall, {reporte['casos']} cases and {c['esperadas']} citations:** detection "
            f"(recall) **{t['deteccion']}%**, precision **{t['precision']}%**, right law and "
            f"status **{t['estado_correcto']}%** of all expected citations. Of the "
            f"{c['con_error']} citations that are wrong (repealed, amended after the date or "
            f"nonexistent), **{t['errores_marcados']}%** are flagged with the right status; "
            f"false alarms on correct citations: **{t['falsas_alarmas']}%** "
            f"({c['falsas_alarmas']} of {c['correctas_detectadas']}).",
            "",
            f"**Blind measurement.** The second held-out set was drawn at random after the last "
            f"change to the extractor and measured once without touching the code: "
            f"{r2['detectadas']} of {r2['esperadas']} citations detected "
            f"({pct(r2['detectadas'], r2['esperadas'])}) and {r2['estado_correcto']} with the "
            f"right law and status ({pct(r2['estado_correcto'], r2['esperadas'])}), with one "
            "false alarm (an *apartado* inside a *fracción*, CFF art. 28, fr. I, apartado B) "
            "that was fixed afterwards. Most misses come from lists whose law is only named in a "
            "heading outside the sentence.",
            "",
            f"**Third blind measurement.** {r3['casos']} random sentences "
            f"and {r3['esperadas']} citations, with the protocol, seed and frozen commits written "
            "down before seeing the sentences "
            "([`evaluacion/reservado3/PROTOCOLO.md`](evaluacion/reservado3/PROTOCOLO.md)), "
            "annotated by hand before running the tool and measured once: "
            f"**{r3['detectadas']} of {r3['esperadas']} detected ({t3['deteccion']}%, 95% CI "
            f"{t3['deteccion_ic95_wilson'][0]} to {t3['deteccion_ic95_wilson'][1]})**, "
            f"precision {t3['precision']}%, and **{r3['estado_correcto']} with the right law and "
            f"status ({t3['ley_y_estado_correctos']}%, 95% CI {t3['ley_y_estado_ic95_wilson'][0]} "
            f"to {t3['ley_y_estado_ic95_wilson'][1]})**. After measuring, five annotation errors "
            "were found: two CPF articles that read «Derogado.» (the tool was right) and three LISR "
            "articles whose amendment was published but not yet in force (the tool was wrong too); "
            f"with them fixed, {k3['reservado3_corregido']['estado_correcto']} "
            f"({k3['ley_y_estado_corregido']}%). The official figure is the measured one. "
            "Misses: lists separated by semicolons in amending decrees, letter ranges "
            "(«87-B a 87-Ñ»), «381 con las fracciones XI a XV», citations to «el presente "
            "Decreto» or to another law named only at the end of a list, and decree article "
            "labels («ARTICULO 2o.-») taken as citations. They were fixed after measuring; the "
            "table row shows the current code, the blind figure stays as measured.",
        ]
    else:
        plantilla = (
            "**{} de {} detectadas ({}%, IC 95% {} a {})**, **{} con ley y estado correctos "
            "({}%, IC 95% {} a {})**, precisión {}%"
        )
        cuarta = [
            "**Cuarta y quinta mediciones a ciegas (las cifras de referencia).** La cuarta: 150 frases al azar y "
            f"{a4['cuentas']['esperadas'] + b4['cuentas']['esperadas']} citas, con el protocolo "
            "publicado antes del sorteo "
            "([`evaluacion/reservado4/PROTOCOLO.md`](evaluacion/reservado4/PROTOCOLO.md)) y medidas "
            "una sola vez. Las anotaron por separado dos agentes de IA que no vieron el código; son "
            "copias del mismo modelo, así que su acuerdo vale menos que el de dos personas.",
            "",
            "- Las 36 leyes de siempre (cuarta): " + plantilla.format(*g4(a4)) + ".",
            "- Las 282 leyes agregadas el 18-12-2026 (quinta, 150 frases nuevas anotadas por dos "
            "modelos distintos, "
            "[`evaluacion/reservado5/PROTOCOLO.md`](evaluacion/reservado5/PROTOCOLO.md)): "
            + plantilla.format(*g4(m5))
            + f". {m5['tasas']['frases_sin_error']} de 150 frases salieron sin ningún error. La "
            f"versión anterior da {antes5}% en las mismas frases.",
            "- Las mismas 282 leyes en la cuarta: " + plantilla.format(*g4(b4)) + ". Una sola "
            "frase trae 100 de las 224 citas, y 43 de las 62 no detectadas son de su rango "
            "«40 a 84», corregido después.",
            "",
        ]
        resumen = [
            f"**En total, {reporte['casos']} casos y {c['esperadas']} citas:** detección "
            f"(recall) **{t['deteccion']}%**, precisión **{t['precision']}%**, ley y estado "
            f"correctos en **{t['estado_correcto']}%** de las citas esperadas. De las "
            f"{c['con_error']} citas erróneas (derogadas, reformadas después de la fecha o "
            f"inexistentes), **{t['errores_marcados']}%** se marcan con el estado correcto; "
            f"falsas alarmas sobre citas correctas: **{t['falsas_alarmas']}%** "
            f"({c['falsas_alarmas']} de {c['correctas_detectadas']}).",
            "",
            f"**Medición a ciegas.** El segundo conjunto reservado se sacó al azar después del "
            f"último cambio al extractor y se midió una sola vez sin tocar el código: "
            f"{r2['detectadas']} de {r2['esperadas']} citas detectadas "
            f"({pct(r2['detectadas'], r2['esperadas'])}) y {r2['estado_correcto']} con ley y "
            f"estado correctos ({pct(r2['estado_correcto'], r2['esperadas'])}), con una falsa "
            "alarma (un apartado dentro de una fracción, CFF art. 28, fr. I, apartado B) que "
            "se corrigió después. La mayoría de las fallas son listas cuya ley sólo se nombra en "
            "un encabezado fuera de la frase.",
            "",
            f"**Tercera medición a ciegas.** {r3['casos']} frases al azar "
            f"y {r3['esperadas']} citas, con el protocolo, la semilla y los commits congelados "
            "escritos antes de ver las frases "
            "([`evaluacion/reservado3/PROTOCOLO.md`](evaluacion/reservado3/PROTOCOLO.md)), "
            "anotadas a mano antes de correr la herramienta y medidas una sola vez: "
            f"**{r3['detectadas']} de {r3['esperadas']} detectadas ({t3['deteccion']}%, IC 95% "
            f"{t3['deteccion_ic95_wilson'][0]} a {t3['deteccion_ic95_wilson'][1]})**, precisión "
            f"{t3['precision']}%, y **{r3['estado_correcto']} con ley y estado correctos "
            f"({t3['ley_y_estado_correctos']}%, IC 95% {t3['ley_y_estado_ic95_wilson'][0]} a "
            f"{t3['ley_y_estado_ic95_wilson'][1]})**. Después de medir aparecieron cinco "
            "errores de anotación: dos artículos del CPF que dicen «Derogado.» (la herramienta tenía "
            "razón) y tres de la LISR cuya reforma ya se publicó pero no está en vigor (la "
            f"herramienta también se equivocaba); corregidos, {k3['reservado3_corregido']['estado_correcto']} "
            f"({k3['ley_y_estado_corregido']}%). La cifra oficial es la medida. Fallas: listas "
            "separadas por punto y coma en decretos de reforma, rangos con letra («87-B a "
            "87-Ñ»), «381 con las fracciones XI a XV», citas a «el presente Decreto» o a otra "
            "ley que sólo se nombra al final de la lista, y rótulos de artículos de decretos "
            "(«ARTICULO 2o.-») tomados como citas. Se corrigieron después de medir; la fila de "
            "la tabla muestra el código actual y la cifra a ciegas queda como se midió.",
        ]
    return "\n".join(filas) + "\n\n" + "\n".join(cuarta + resumen)


def bloque_remisiones(d: dict, idioma: str) -> str:
    futuras = [r for r in d["remisiones"] if r["rota_desde"]]
    n, a, ley, f = d["total"], d["articulos"], d["leyes"], len(futuras)
    url = "https://beg-lag.github.io/verifica-citas/remisiones.html"
    if idioma == "en":
        texto = (
            f"**[{a} articles in force, in {ley} laws]({url})** cite, by name of the law, an article, "
            f"*fracción* or *inciso* that is repealed or does not exist today ({n} references)."
        )
        if f:
            texto += f" Another {f} will break when amendments already published enter into force."
    else:
        texto = (
            f"**[{a} artículos vigentes, en {ley} leyes]({url})** citan, con el nombre de la ley, un "
            f"artículo, fracción o inciso que hoy está derogado o no existe ({n} remisiones)."
        )
        if f:
            texto += f" Otras {f} se rompen cuando entren en vigor reformas ya publicadas."
    return texto


def main() -> None:
    reporte = evaluar(RAIZ / "evaluacion" / "casos.json", Datos(RAIZ / "docs" / "data"))
    ciega = json.loads((RAIZ / "evaluacion" / "medicion_ciega_reservado2.json").read_text("utf-8"))
    ciega3 = json.loads((RAIZ / "evaluacion" / "medicion_ciega_reservado3.json").read_text("utf-8"))
    ciega4 = json.loads((RAIZ / "evaluacion" / "reservado4" / "medicion.json").read_text("utf-8"))
    ciega5 = json.loads((RAIZ / "evaluacion" / "reservado5" / "medicion.json").read_text("utf-8"))
    remisiones = json.loads((RAIZ / "docs" / "data" / "remisiones.json").read_text("utf-8"))
    catalogo = json.loads((RAIZ / "docs" / "data" / "catalogo.json").read_text("utf-8"))
    for nombre, idioma in (("README.md", "en"), ("README.es.md", "es")):
        ruta = RAIZ / nombre
        texto = ruta.read_text("utf-8")
        nuevo = re.sub(
            r"(<!-- evaluacion:inicio -->).*?(<!-- evaluacion:fin -->)",
            lambda m, i=idioma: (
                m[1] + "\n" + bloque(reporte, ciega, ciega3, ciega4, ciega5, i) + "\n" + m[2]
            ),
            texto,
            flags=re.S,
        )
        nuevo = re.sub(
            r"(<!-- remisiones:inicio -->).*?(<!-- remisiones:fin -->)",
            lambda m, i=idioma: m[1] + "\n" + bloque_remisiones(remisiones, i) + "\n" + m[2],
            nuevo,
            flags=re.S,
        )
        nuevo = re.sub(
            r"(<!-- cifras:inicio -->).*?(<!-- cifras:fin -->)",
            lambda m, i=idioma: m[1] + "\n" + cifras(catalogo, ciega4, ciega5, i) + "\n" + m[2],
            nuevo,
            flags=re.S,
        )
        ruta.write_text(nuevo, encoding="utf-8")
        print(f"{nombre}: actualizado")


if __name__ == "__main__":
    main()
