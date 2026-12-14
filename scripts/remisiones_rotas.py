"""Remisiones rotas en el texto vigente de las 36 leyes de leyes-mx.

    uv run python scripts/remisiones_rotas.py

Recorre cada artículo vigente (no derogado) de la versión más reciente de cada
ley, extrae sus citas con verifica-citas y conserva las que apuntan, con la ley
escrita en la propia cita («de esta Ley», «del Código Fiscal de la Federación»),
a un artículo, fracción o inciso que hoy está derogado o no existe.

Escribe docs/data/remisiones.json (lo lee la página remisiones.html) e
informes/remisiones-rotas.md. Se descartan, y se cuentan aparte:

* citas sin ley escrita: suelen ser listas cuya ley está en un encabezado y
  darían falsos positivos;
* fracciones derogadas que sólo caen dentro de un rango («fracciones I a V»);
* las que se revisaron a mano y no son remisiones rotas (informes/excluidas.json).

No es opinión legal: dice qué remite a qué y qué dice hoy el texto de destino.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

from verifica_citas.articulos import esta_derogado
from verifica_citas.extraer import extraer
from verifica_citas.verificar import Datos, dof, verificar

RAIZ = Path(__file__).resolve().parents[1]
RANGO = re.compile(r"fracci(?:o|ó)n(?:es)?\s+([IVXLC]+)\s+a(?:\s+la)?\s+([IVXLC]+)", re.I)


def _en_rango(texto: str, fraccion: str | None) -> bool:
    from verifica_citas.texto import romano_a_entero

    if not fraccion:
        return False
    valor = romano_a_entero(fraccion.split()[0])
    for m in RANGO.finditer(texto):
        a, b = romano_a_entero(m[1]), romano_a_entero(m[2])
        if a and b and valor and a < valor < b:
            return True
    return False


def main() -> None:
    datos = Datos(RAIZ / "docs" / "data")
    excluidas = json.loads((RAIZ / "informes" / "excluidas.json").read_text("utf-8"))
    claves_excluidas = {(e["ley"], e["articulo"], e["destino"]) for e in excluidas["excluidas"]}
    hoy = datos.catalogo["leyes_mx"]["fecha"]
    filas: list[dict] = []
    descartes = Counter()
    for info in datos.catalogo["leyes"]:
        slug = info["slug"]
        ley = datos.ley(slug)
        ultima = len(ley["versiones"]) - 1
        for clave, art in ley["articulos"].items():
            tramo = next((t for t in art["t"] if t[0] <= ultima <= t[1]), None)
            if tramo is None:
                continue
            texto = ley["textos"][tramo[2]]
            if esta_derogado(texto):
                continue
            for c in extraer(texto, ley_por_omision=slug):
                if c.ley.tipo != "corpus":
                    continue
                r = verificar(c, datos, hoy)
                if r.estado not in ("derogado", "no_existe"):
                    continue
                if not c.ley.escrito:
                    descartes["sin ley escrita en la cita"] += 1
                    continue
                if _en_rango(c.texto, c.fraccion):
                    descartes["fracción dentro de un rango"] += 1
                    continue
                destino = f"{c.ley.slug}:{c.describir()}"
                if (slug, clave, destino) in claves_excluidas:
                    descartes["revisada a mano: no es remisión rota"] += 1
                    continue
                filas.append(
                    {
                        "ley": slug,
                        "abreviatura": ley["abreviatura"],
                        "articulo": clave,
                        "etiqueta": art["e"].rstrip("."),
                        "texto_desde": ley["versiones"][tramo[0]]["dof"],
                        "destino": destino,
                        "destino_ley": c.ley.slug,
                        "destino_abreviatura": datos.ley(c.ley.slug)["abreviatura"],
                        "cita": c.describir(),
                        "fragmento": c.texto,
                        "contexto": _contexto(texto, c.inicio, c.fin),
                        "estado": r.estado,
                        "motivo": r.motivo,
                        "derogado_desde": _derogado_desde(r.motivo),
                        "enlace": r.enlace
                        or f"https://github.com/BEG-lag/leyes-mx/blob/main/leyes/{c.ley.slug}.md",
                    }
                )
    # Una fila por remisión distinta (la misma cita puede repetirse en un artículo).
    unicas: dict[tuple, dict] = {}
    for f in filas:
        unicas.setdefault((f["ley"], f["articulo"], f["destino"]), f)
    filas = sorted(unicas.values(), key=lambda f: (f["ley"], _orden(f["articulo"]), f["destino"]))
    for f in filas:
        f["posterior"] = bool(f["derogado_desde"] and f["texto_desde"] > f["derogado_desde"])
    salida = {
        "fecha": hoy,
        "leyes_mx": datos.catalogo["leyes_mx"],
        "total": len(filas),
        "descartes": dict(descartes),
        "remisiones": filas,
    }
    (RAIZ / "docs" / "data" / "remisiones.json").write_text(
        json.dumps(salida, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    (RAIZ / "informes" / "remisiones-rotas.md").write_text(_markdown(salida), encoding="utf-8")
    print(f"{len(filas)} remisiones rotas; descartes: {dict(descartes)}")


def _contexto(texto: str, inicio: int, fin: int, margen: int = 140) -> str:
    a = max(0, inicio - margen)
    a = texto.rfind(" ", 0, a) + 1 if a > 0 else 0
    b = texto.find(" ", min(len(texto), fin + 60))
    b = len(texto) if b < 0 else b
    frag = re.sub(r"\*[^*\n]+\*", " ", texto[a:b])
    frag = " ".join(re.sub(r"\*[^*\n]*$|^[^*\n]*\*", " ", frag).split())
    return ("…" if a > 0 else "") + frag + ("…" if b < len(texto) else "")


def _derogado_desde(motivo: str) -> str | None:
    m = re.search(r"desde la versión DOF (\d\d)-(\d\d)-(\d{4})", motivo)
    return f"{m[3]}-{m[2]}-{m[1]}" if m else None


def _orden(clave: str) -> tuple:
    partes = clave.split("-")
    return (int(partes[0]), partes[1:])


def _markdown(s: dict) -> str:
    lineas = [
        "# Remisiones rotas en el texto vigente de las leyes federales",
        "",
        f"Generado con verifica-citas sobre leyes-mx (commit `{s['leyes_mx']['commit'][:7]}`, "
        f"{dof(s['leyes_mx']['fecha'])}). **{s['total']} remisiones** de un artículo vigente a un "
        "artículo, fracción o inciso que hoy está derogado o no existe. Se regenera con "
        "`uv run python scripts/remisiones_rotas.py`; versión navegable en "
        "<https://beg-lag.github.io/verifica-citas/remisiones.html>.",
        "",
        "> [!IMPORTANT]",
        "> No constituye opinión legal. El informe sólo dice qué remite a qué y qué dice hoy el "
        "texto de destino; el alcance de una remisión a un precepto derogado (si se entiende "
        "hecha a la disposición que lo sustituyó, si deja sin materia la norma que remite) es "
        "cuestión de interpretación que debe validarse con la autoridad competente. Sólo el DOF "
        "es fuente auténtica.",
        "",
        "Columnas: *texto desde* es la versión desde la que el artículo que remite tiene su "
        "redacción actual; si es posterior a la derogación del destino (marca **⚠**), la "
        "remisión se escribió o se reiteró cuando el destino ya estaba derogado.",
        "",
        "Descartados: "
        + "; ".join(f"{k}: {v}" for k, v in s["descartes"].items())
        + " (ver el método en `scripts/remisiones_rotas.py`).",
        "",
    ]
    actual = None
    for f in s["remisiones"]:
        if f["ley"] != actual:
            actual = f["ley"]
            lineas += [
                "",
                f"## {f['abreviatura']}",
                "",
                "| Artículo que remite | Texto desde | Remite a | Estado del destino | Fragmento |",
                "| --- | --- | --- | --- | --- |",
            ]
        marca = " ⚠" if f["posterior"] else ""
        estado = "No existe" if f["estado"] == "no_existe" else "Derogado"
        if f["derogado_desde"]:
            estado += f" (desde DOF {dof(f['derogado_desde'])})"
        frag = f["fragmento"].replace("|", "/")
        lineas.append(
            f"| {f['etiqueta']} | DOF {dof(f['texto_desde'])}{marca} | "
            f"[{f['cita']} {f['destino_abreviatura']}]({f['enlace']}) | {estado} | «{frag}» |"
        )
    return "\n".join(lineas) + "\n"


if __name__ == "__main__":
    main()
