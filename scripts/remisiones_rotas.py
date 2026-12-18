"""Remisiones rotas en el texto vigente de 36 leyes de leyes-mx (``LEYES_REVISADAS``).

    uv run python scripts/remisiones_rotas.py

Recorre cada artículo vigente (no derogado) de la versión de cada ley que rige hoy,
extrae sus citas con verifica-citas y conserva las que apuntan, con la ley
escrita en la propia cita («de esta Ley», «del Código Fiscal de la Federación»),
a un artículo, fracción o inciso que hoy está derogado o no existe.

Escribe docs/data/remisiones.json (lo lee la página remisiones.html) e
informes/remisiones-rotas.md. Se descartan, y se cuentan aparte:

* citas sin ley escrita: suelen ser listas cuya ley está en un encabezado y
  darían falsos positivos;
* fracciones derogadas que sólo caen dentro de un rango («fracciones I a V»);
* las que se revisaron a mano y no son remisiones rotas (informes/excluidas.json).

Las reformas publicadas que entran en vigor en una fecha futura no cuentan todavía:
lo que romperán se enlista aparte, con su fecha (``rota_desde``).

No es opinión legal: dice qué remite a qué y qué dice hoy el texto de destino.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

from verifica_citas.articulos import esta_derogado
from verifica_citas.extraer import extraer
from verifica_citas.verificar import Datos, dof, verificar, version_en

RAIZ = Path(__file__).resolve().parents[1]
# El informe es público y cada remisión se revisa a mano antes de difundirla. Las leyes que
# se agreguen a leyes-mx entran aquí cuando alguien haya revisado las suyas.
LEYES_REVISADAS = [
    "cpeum",
    "cff",
    "lisr",
    "lft",
    "ccf",
    "ccom",
    "cnpcf",
    "cnpp",
    "cpf",
    "lagra",
    "lamp",
    "lan",
    "lansi",
    "lbio",
    "lcne",
    "lepecfe",
    "lepepm",
    "lfce",
    "lfda",
    "lfpa",
    "lfpc",
    "lfpdppp",
    "lfppi",
    "lgag",
    "lgeepa",
    "lgeo",
    "lgra",
    "lgsm",
    "lgtoc",
    "lie",
    "lih",
    "lmin",
    "loapf",
    "lpte",
    "lse",
    "lsh",
]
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


def _normal(texto: str) -> str:
    return " ".join(texto.replace("\\", "").replace("*", "").split())


def _escrita_desde(ley: dict, art: dict, vi: int, fragmento: str) -> int:
    """Primera versión desde la que el artículo contiene, sin interrupción, esta remisión."""
    buscado = _normal(fragmento)
    while vi > 0:
        previo = next((t[2] for t in art["t"] if t[0] <= vi - 1 <= t[1]), None)
        if previo is None or buscado not in _normal(ley["textos"][previo]):
            break
        vi -= 1
    return vi


def rotas(datos: Datos, fecha: str) -> tuple[dict[tuple, dict], Counter]:
    """Remisiones rotas en el texto que rige en ``fecha``, por (ley, artículo, destino)."""
    excluidas = json.loads((RAIZ / "informes" / "excluidas.json").read_text("utf-8"))
    claves_excluidas = {(e["ley"], e["articulo"], e["destino"]) for e in excluidas["excluidas"]}
    filas: dict[tuple, dict] = {}
    descartes = Counter()
    for slug in LEYES_REVISADAS:
        ley = datos.ley(slug)
        vi = version_en(ley["versiones"], fecha)
        for clave, art in ley["articulos"].items():
            tramo = next((t for t in art["t"] if t[0] <= vi <= t[1]), None)
            if tramo is None:
                continue
            texto = ley["textos"][tramo[2]]
            if esta_derogado(texto):
                continue
            for c in extraer(texto, ley_por_omision=slug):
                if c.ley.tipo != "corpus" or c.ley.slug not in LEYES_REVISADAS:
                    continue
                r = verificar(c, datos, fecha)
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
                escrita = ley["versiones"][_escrita_desde(ley, art, vi, c.texto)]["dof"]
                # La misma cita puede repetirse en un artículo: cuenta una vez.
                filas.setdefault(
                    (slug, clave, destino),
                    {
                        "ley": slug,
                        "abreviatura": ley["abreviatura"],
                        "articulo": clave,
                        "etiqueta": art["e"].rstrip("."),
                        "escrita_desde": escrita,
                        "destino": destino,
                        "destino_ley": c.ley.slug,
                        "destino_abreviatura": datos.ley(c.ley.slug)["abreviatura"],
                        "cita": c.describir(),
                        "fragmento": c.texto,
                        "contexto": _contexto(texto, c.inicio, c.fin),
                        "estado": r.estado,
                        "motivo": r.motivo,
                        "derogado_desde": r.derogado_desde,
                        "rota_desde": None,
                        "enlace": r.enlace
                        or f"https://github.com/BEG-lag/leyes-mx/blob/main/leyes/{c.ley.slug}.md",
                        "posterior": bool(r.derogado_version and escrita > r.derogado_version),
                    },
                )
    return filas, descartes


def main() -> None:
    datos = Datos(RAIZ / "docs" / "data")
    hoy = datos.catalogo["leyes_mx"]["fecha"]
    filas, descartes = rotas(datos, hoy)
    # Reformas ya publicadas que entran en vigor después: lo que romperán, con su fecha.
    futuras = {
        v["vigor"]
        for slug in LEYES_REVISADAS
        for v in datos.ley(slug)["versiones"]
        if v.get("vigor", "") > hoy
    }
    for fecha in sorted(futuras):
        for clave, fila in rotas(datos, fecha)[0].items():
            if clave not in filas:
                filas[clave] = {**fila, "rota_desde": fecha}
    lista = sorted(filas.values(), key=lambda f: (f["ley"], _orden(f["articulo"]), f["destino"]))
    actuales = [f for f in lista if not f["rota_desde"]]
    salida = {
        "fecha": hoy,
        "leyes_mx": datos.catalogo["leyes_mx"],
        "total": len(actuales),
        "articulos": len({(f["ley"], f["articulo"]) for f in actuales}),
        "leyes": len({f["ley"] for f in actuales}),
        "descartes": dict(descartes),
        "remisiones": lista,
    }
    (RAIZ / "docs" / "data" / "remisiones.json").write_text(
        json.dumps(salida, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    (RAIZ / "informes" / "remisiones-rotas.md").write_text(_markdown(salida), encoding="utf-8")
    print(
        f"{salida['total']} remisiones rotas en {salida['articulos']} artículos; "
        f"{len(lista) - len(actuales)} por romperse; descartes: {dict(descartes)}"
    )


def _contexto(texto: str, inicio: int, fin: int, margen: int = 140) -> str:
    a = max(0, inicio - margen)
    a = texto.rfind(" ", 0, a) + 1 if a > 0 else 0
    b = texto.find(" ", min(len(texto), fin + 60))
    b = len(texto) if b < 0 else b
    frag = re.sub(r"\*[^*\n]+\*", " ", texto[a:b])
    frag = " ".join(re.sub(r"\*[^*\n]*$|^[^*\n]*\*", " ", frag).split())
    return ("…" if a > 0 else "") + frag + ("…" if b < len(texto) else "")


def _orden(clave: str) -> tuple:
    partes = clave.split("-")
    return (int(partes[0]), partes[1:])


def _tabla(filas: list[dict]) -> list[str]:
    lineas: list[str] = []
    actual = None
    for f in filas:
        if f["ley"] != actual:
            actual = f["ley"]
            lineas += [
                "",
                f"### {f['abreviatura']}",
                "",
                "| Artículo que remite | Escrita desde | Remite a | Estado del destino | Fragmento |",
                "| --- | --- | --- | --- | --- |",
            ]
        marca = " ⚠" if f["posterior"] else ""
        estado = "No existe" if f["estado"] == "no_existe" else "Derogado"
        if f["derogado_desde"]:
            estado += f" (DOF {dof(f['derogado_desde'])})"
        frag = f["fragmento"].replace("|", "/")
        lineas.append(
            f"| {f['etiqueta']} | DOF {dof(f['escrita_desde'])}{marca} | "
            f"[{f['cita']} {f['destino_abreviatura']}]({f['enlace']}) | {estado} | «{frag}» |"
        )
    return lineas


def _markdown(s: dict) -> str:
    actuales = [f for f in s["remisiones"] if not f["rota_desde"]]
    lineas = [
        "# Remisiones rotas en el texto vigente de las leyes federales",
        "",
        f"Generado con verifica-citas sobre leyes-mx (commit `{s['leyes_mx']['commit'][:7]}`, "
        f"{dof(s['leyes_mx']['fecha'])}). **{s['total']} remisiones, en {s['articulos']} artículos "
        f"de {s['leyes']} leyes,** de un artículo vigente a un artículo, fracción o inciso que hoy "
        "está derogado o no existe. Se regenera con "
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
        "Columnas: *escrita desde* es la versión del archivo desde la que el artículo contiene esa "
        "remisión con esas palabras. La marca **⚠** indica que se escribió en una versión "
        "posterior a la que derogó el destino. La fecha de derogación es la del decreto, según la "
        "nota de la Cámara.",
        "",
        "Descartados: "
        + "; ".join(f"{k}: {v}" for k, v in s["descartes"].items())
        + " (ver el método en `scripts/remisiones_rotas.py`).",
        "",
        "## Rotas hoy",
        *_tabla(actuales),
    ]
    for fecha in sorted({f["rota_desde"] for f in s["remisiones"] if f["rota_desde"]}):
        lineas += [
            "",
            f"## Se rompen el {dof(fecha)}",
            "",
            "El decreto que deroga el destino ya se publicó, pero entra en vigor en esa fecha.",
            *_tabla([f for f in s["remisiones"] if f["rota_desde"] == fecha]),
        ]
    return "\n".join(lineas) + "\n"


if __name__ == "__main__":
    main()
