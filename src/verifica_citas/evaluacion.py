"""Medición contra el conjunto de prueba (``evaluacion/casos.json``).

La misma cuenta la hace ``tests/js/evaluar.mjs`` para la versión del navegador,
así que las cifras de ambas implementaciones son comparables.

Una cita esperada se da por *detectada* si el extractor encontró, en el mismo
caso, una cita al mismo artículo y fracción. Sobre las detectadas se mide si la
ley y el estado coinciden con lo anotado.
"""

from __future__ import annotations

import json
from pathlib import Path

from .extraer import extraer
from .verificar import Datos, verificar

PROBLEMAS = {"reformado", "derogado", "invalido", "no_existe"}


def _emparejar(esperadas: list[dict], obtenidas: list[dict]) -> list[tuple[dict, dict | None]]:
    libres = list(obtenidas)
    pares: list[tuple[dict, dict | None]] = []
    for e in esperadas:
        candidatas = [
            o for o in libres if o["articulo"] == e["articulo"] and o["fraccion"] == e["fraccion"]
        ]
        candidatas.sort(key=lambda o: (o["ley"] != e["ley"], o["estado"] != e["estado"]))
        elegida = candidatas[0] if candidatas else None
        if elegida is not None:
            libres.remove(elegida)
        pares.append((e, elegida))
    return pares


def obtener(caso: dict, datos: Datos, corpus: set[str] | None = None) -> list[dict]:
    """Citas y estados del caso. Con ``corpus``, las demás leyes cuentan como no cubiertas."""
    citas = extraer(caso["texto"], ley_por_omision=caso.get("ley_por_omision"))
    salida = []
    for c in citas:
        slug, estado = c.ley.slug, verificar(c, datos, caso.get("fecha")).estado
        if slug and (slug not in corpus if corpus else not datos.tiene(slug)):
            slug, estado = None, "no_cubierta"
        salida.append(
            {"ley": slug, "articulo": c.articulo, "fraccion": c.fraccion, "estado": estado}
        )
    return salida


def evaluar(ruta: Path, datos: Datos, obtener_fn=None) -> dict:
    prueba = json.loads(Path(ruta).read_text("utf-8"))
    casos = prueba["casos"]
    corpus = set(prueba.get("corpus", []))
    obtener_fn = obtener_fn or (lambda caso: obtener(caso, datos, corpus))
    cuentas = {
        "esperadas": 0,
        "obtenidas": 0,
        "detectadas": 0,
        "ley_correcta": 0,
        "estado_correcto": 0,
        "con_error": 0,
        "errores_marcados": 0,
        "correctas_detectadas": 0,
        "falsas_alarmas": 0,
    }
    por_categoria: dict[str, dict] = {}
    fallos: list[dict] = []
    for caso in casos:
        obtenidas = obtener_fn(caso)
        pares = _emparejar(caso["esperado"], obtenidas)
        cat = por_categoria.setdefault(
            caso["categoria"], {"casos": 0, "esperadas": 0, "detectadas": 0, "estado_correcto": 0}
        )
        cat["casos"] += 1
        cuentas["esperadas"] += len(caso["esperado"])
        cuentas["obtenidas"] += len(obtenidas)
        cat["esperadas"] += len(caso["esperado"])
        usadas = [o for _, o in pares if o is not None]
        for e, o in pares:
            if e["estado"] in PROBLEMAS:
                cuentas["con_error"] += 1
            if o is None:
                fallos.append({"caso": caso["id"], "tipo": "no detectada", "esperado": e})
                continue
            cuentas["detectadas"] += 1
            cat["detectadas"] += 1
            ley_ok = o["ley"] == e["ley"]
            cuentas["ley_correcta"] += ley_ok
            estado_ok = ley_ok and o["estado"] == e["estado"]
            cuentas["estado_correcto"] += estado_ok
            cat["estado_correcto"] += estado_ok
            if e["estado"] in PROBLEMAS and estado_ok:
                cuentas["errores_marcados"] += 1
            if e["estado"] == "vigente":
                cuentas["correctas_detectadas"] += 1
                if o["estado"] in PROBLEMAS:
                    cuentas["falsas_alarmas"] += 1
            if not estado_ok:
                fallos.append({"caso": caso["id"], "tipo": "estado", "esperado": e, "obtenido": o})
        for o in obtenidas:
            if not any(o is u for u in usadas):
                fallos.append({"caso": caso["id"], "tipo": "de más", "obtenido": o})

    def pct(a: int, b: int) -> float:
        return round(100 * a / b, 1) if b else 0.0

    return {
        "casos": len(casos),
        "cuentas": cuentas,
        "tasas": {
            "deteccion": pct(cuentas["detectadas"], cuentas["esperadas"]),
            "precision": pct(cuentas["detectadas"], cuentas["obtenidas"]),
            "ley_correcta": pct(cuentas["ley_correcta"], cuentas["detectadas"]),
            "estado_correcto": pct(cuentas["estado_correcto"], cuentas["esperadas"]),
            "errores_marcados": pct(cuentas["errores_marcados"], cuentas["con_error"]),
            "falsas_alarmas": pct(cuentas["falsas_alarmas"], cuentas["correctas_detectadas"]),
        },
        "por_categoria": por_categoria,
        "fallos": fallos,
    }


def formatear(reporte: dict) -> str:
    c, t = reporte["cuentas"], reporte["tasas"]
    lineas = [
        f"Casos: {reporte['casos']} · citas esperadas: {c['esperadas']} · obtenidas: {c['obtenidas']}",
        f"Detección (recall):        {t['deteccion']}%  ({c['detectadas']}/{c['esperadas']})",
        f"Precisión:                 {t['precision']}%  ({c['detectadas']}/{c['obtenidas']})",
        f"Ley correcta:              {t['ley_correcta']}%  ({c['ley_correcta']}/{c['detectadas']})",
        f"Estado correcto:           {t['estado_correcto']}%  ({c['estado_correcto']}/{c['esperadas']})",
        f"Citas erróneas marcadas:   {t['errores_marcados']}%  ({c['errores_marcados']}/{c['con_error']})",
        f"Falsas alarmas:            {t['falsas_alarmas']}%  ({c['falsas_alarmas']}/{c['correctas_detectadas']})",
    ]
    for nombre, cat in reporte["por_categoria"].items():
        lineas.append(
            f"  {nombre:<9} {cat['casos']:>3} casos, {cat['detectadas']}/{cat['esperadas']} detectadas, "
            f"{cat['estado_correcto']} con estado correcto"
        )
    if reporte["fallos"]:
        lineas.append("Fallos:")
        for f in reporte["fallos"]:
            lineas.append(
                f"  {f['caso']}: {f['tipo']} {f.get('esperado', '')} {f.get('obtenido', '')}"
            )
    return "\n".join(lineas)
