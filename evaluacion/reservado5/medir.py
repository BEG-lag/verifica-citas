"""Mide una versión de verifica-citas contra las anotaciones de reservado5.

    uv run python medir.py --datos docs/data --version actual

Se corre con el paquete instalado de la versión que se mide. No cambia nada de ella: usa
sus funciones públicas y el mismo emparejamiento de ``verifica-citas evaluar``.
"""

from __future__ import annotations

import argparse
import json
import random
from math import sqrt
from pathlib import Path

from verifica_citas.evaluacion import PROBLEMAS, _emparejar
from verifica_citas.extraer import extraer
from verifica_citas.verificar import Datos, verificar

AQUI = Path(__file__).resolve().parent


def wilson(k: int, n: int, z: float = 1.959964) -> list[float]:
    if not n:
        return [0.0, 0.0]
    p, d = k / n, 1 + z * z / n
    centro, medio = p + z * z / (2 * n), z * sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return [round(100 * (centro - medio) / d, 1), round(100 * (centro + medio) / d, 1)]


def remuestreo(frases: list[tuple[int, int, int]], veces: int = 10000) -> list[float]:
    """Intervalo al 95 % remuestreando frases: las citas de una misma frase no son independientes."""
    azar = random.Random(5)
    tasas = []
    for _ in range(veces):
        m = azar.choices(frases, k=len(frases))
        tasas.append(100 * sum(x[1] for x in m) / sum(x[0] for x in m))
    tasas.sort()
    return [round(tasas[int(veces * 0.025)], 1), round(tasas[int(veces * 0.975)], 1)]


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--datos", required=True)
    p.add_argument("--version", required=True)
    args = p.parse_args()
    datos = Datos(args.datos)
    cubiertas = {ley["slug"] for ley in datos.catalogo["leyes"]}
    frases = json.loads((AQUI / "muestra.json").read_text("utf-8"))["frases"]
    notas = json.loads((AQUI / "anotaciones.json").read_text("utf-8"))
    c = dict.fromkeys(
        [
            "frases",
            "esperadas",
            "obtenidas",
            "detectadas",
            "ley_correcta",
            "estado_correcto",
            "con_error",
            "errores_marcados",
            "correctas_detectadas",
            "falsas_alarmas",
        ],
        0,
    )
    fallos = []
    por_frase: list[tuple[int, int, int]] = []  # citas, detectadas, fallos
    for f in frases:
        c["frases"] += 1
        esperadas = [
            e
            if e["ley"] is None or e["ley"] in cubiertas
            else {**e, "ley": None, "estado": "no_cubierta"}
            for e in notas[f["id"]]
        ]
        obtenidas = []
        for cita in extraer(f["texto"], ley_por_omision=f["ley"]):
            r = verificar(cita, datos, None)
            slug = cita.ley.slug if cita.ley.slug in cubiertas else None
            obtenidas.append(
                {
                    "ley": slug,
                    "articulo": cita.articulo,
                    "fraccion": cita.fraccion,
                    "estado": r.estado,
                }
            )
        c["esperadas"] += len(esperadas)
        c["obtenidas"] += len(obtenidas)
        usadas = []
        for e, o in _emparejar(esperadas, obtenidas):
            c["con_error"] += e["estado"] in PROBLEMAS
            if o is None:
                fallos.append({"frase": f["id"], "tipo": "no detectada", "esperada": e})
                continue
            usadas.append(id(o))
            c["detectadas"] += 1
            ley = o["ley"] == e["ley"]
            bien = ley and o["estado"] == e["estado"]
            c["ley_correcta"] += ley
            c["estado_correcto"] += bien
            c["errores_marcados"] += bien and e["estado"] in PROBLEMAS
            if e["estado"] == "vigente":
                c["correctas_detectadas"] += 1
                c["falsas_alarmas"] += o["estado"] in PROBLEMAS
            if not bien:
                fallos.append(
                    {"frase": f["id"], "tipo": "ley o estado", "esperada": e, "obtenida": o}
                )
        fallos += [
            {"frase": f["id"], "tipo": "de más", "obtenida": o}
            for o in obtenidas
            if id(o) not in usadas
        ]
        por_frase.append(
            (len(esperadas), len(usadas), sum(1 for x in fallos if x["frase"] == f["id"]))
        )
    n = c["esperadas"]
    con_citas = [x for x in por_frase if x[0]]
    bien = sum(1 for _, _, malas in por_frase if not malas)
    resultado = {
        "cuentas": c,
        "tasas": {
            "deteccion": round(100 * c["detectadas"] / n, 1),
            "deteccion_ic95_wilson": wilson(c["detectadas"], n),
            "deteccion_ic95_por_frase": remuestreo(con_citas),
            "frases_sin_error": bien,
            "frases_sin_error_pct": round(100 * bien / c["frases"], 1),
            "frases_sin_error_ic95_wilson": wilson(bien, c["frases"]),
            "ley_y_estado_correctos": round(100 * c["estado_correcto"] / n, 1),
            "ley_y_estado_ic95_wilson": wilson(c["estado_correcto"], n),
            "precision": round(100 * c["detectadas"] / max(1, c["obtenidas"]), 1),
        },
        "fallos": fallos,
    }
    ruta = AQUI / "medicion.json"
    todo = json.loads(ruta.read_text("utf-8")) if ruta.exists() else {}
    clave = args.version
    if clave in todo:
        raise SystemExit(f"{clave} ya se midió; el protocolo permite una sola medición.")
    todo[clave] = resultado
    ruta.write_text(json.dumps(todo, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(
        clave, json.dumps({"cuentas": c, "tasas": resultado["tasas"]}, ensure_ascii=False, indent=1)
    )


if __name__ == "__main__":
    main()
