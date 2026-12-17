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
        "reservado3": "Held out 3: random sentences, protocol fixed in advance, measured blind once",
        "negativo": "Negative: numbers and contract clauses, no citations",
    },
    "es": {
        "real": "Reales: frases de leyes federales que citan otra ley",
        "escrito": "Redactados: estilo demanda, dictamen y contrato, con fechas",
        "reservado": "Reservados 1: frases al azar, usadas después para corregir fallas",
        "reservado2": "Reservados 2: frases al azar, medidas a ciegas una vez",
        "reservado3": "Reservados 3: frases al azar, protocolo previo, medidas a ciegas una vez",
        "negativo": "Negativos: números y cláusulas, sin citas",
    },
}


def pct(a: int, b: int) -> str:
    return f"{round(100 * a / b, 1)}%" if b else "n/a"


def bloque(reporte: dict, ciega: dict, idioma: str) -> str:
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
    if idioma == "en":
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
            "that was fixed afterwards. That is the honest number for unseen text. Most misses "
            "come from lists whose law is only named in a heading outside the sentence.",
        ]
    else:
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
            "se corrigió después. Esa es la cifra honesta para texto nuevo. La mayoría de las "
            "fallas son listas cuya ley sólo se nombra en un encabezado fuera de la frase.",
        ]
    return "\n".join(filas) + "\n\n" + "\n".join(resumen)


def main() -> None:
    reporte = evaluar(RAIZ / "evaluacion" / "casos.json", Datos(RAIZ / "docs" / "data"))
    ciega = json.loads((RAIZ / "evaluacion" / "medicion_ciega_reservado2.json").read_text("utf-8"))
    for nombre, idioma in (("README.md", "en"), ("README.es.md", "es")):
        ruta = RAIZ / nombre
        texto = ruta.read_text("utf-8")
        nuevo = re.sub(
            r"(<!-- evaluacion:inicio -->).*?(<!-- evaluacion:fin -->)",
            lambda m, i=idioma: m[1] + "\n" + bloque(reporte, ciega, i) + "\n" + m[2],
            texto,
            flags=re.S,
        )
        ruta.write_text(nuevo, encoding="utf-8")
        print(f"{nombre}: actualizado")


if __name__ == "__main__":
    main()
