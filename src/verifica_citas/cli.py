"""Línea de comandos: ``verifica-citas revisar escrito.docx --fecha 2020-01-01``."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

from . import __version__
from .documentos import leer, linea_columna
from .extraer import extraer
from .fuentes import (
    URL_DATOS,
    URL_LEYES_MX,
    abrir,
    construir_desde,
    descargar_todo,
    directorio_por_omision,
)
from .tesis import ESTADOS_TESIS, CitaTesis, extraer_tesis
from .verificar import Resultado, dof, hoy_mx, verificar

MARCAS = {
    "vigente": "OK",
    "reformado": "REF",
    "derogado": "DER",
    "invalido": "INVA",
    "no_existe": "NOEX",
    "no_cubierta": "FUERA",
    "sin_ley": "SINLEY",
}
PROBLEMAS = {"reformado", "derogado", "invalido", "no_existe"}
MARCAS_TESIS = {"enlazada": "TESIS", "sin_registro": "SINREG", "registro_invalido": "REGINV"}


def _fecha(texto: str) -> str:
    texto = texto.strip().lower()
    if texto in ("", "hoy"):
        return ""
    if len(texto) == 10 and texto[2] in "-/" and texto[5] in "-/":
        d, m, a = texto[:2], texto[3:5], texto[6:]
        texto = f"{a}-{m}-{d}"
    try:
        return date.fromisoformat(texto).isoformat()
    except ValueError as e:
        raise argparse.ArgumentTypeError(
            f"Fecha no válida: {texto!r}. Usa AAAA-MM-DD o DD-MM-AAAA."
        ) from e


def _linea(nombre: str, texto: str, r: Resultado, abrev: dict[str, str]) -> str:
    c = r.cita
    ln, col = linea_columna(texto, c.inicio)
    ley = c.ley.ley.nombre if c.ley.ley else (c.ley.escrito or "?")
    if c.ley.slug:
        ley = abrev.get(c.ley.slug, ley)
    return (
        f"{nombre}:{ln}:{col}  {MARCAS[r.estado]:<6} {c.describir()} · {ley}\n"
        f"    {r.etiqueta_estado}. {r.motivo}" + "".join(f"\n    Aviso: {a}" for a in r.avisos)
    )


def _linea_tesis(nombre: str, texto: str, t: CitaTesis) -> str:
    ln, col = linea_columna(texto, t.inicio)
    cola = f"\n    {t.url}" if t.url else ""
    return (
        f"{nombre}:{ln}:{col}  {MARCAS_TESIS[t.estado]:<6} {t.describir()}"
        + (f" · {t.organo}" if t.organo else "")
        + f"\n    {ESTADOS_TESIS[t.estado]}. {t.motivo}"
        + "".join(f"\n    Aviso: {a}" for a in t.avisos)
        + cola
    )


def _markdown_tesis(tesis: list[CitaTesis]) -> str:
    if not tesis:
        return ""
    filas = [
        "",
        "## Tesis citadas",
        "",
        "Se revisa el formato y se enlaza al SJF por registro digital; no se comprueba que la tesis "
        "exista ni lo que dice.",
        "",
        "| # | Tesis | Órgano | Estado | Detalle |",
        "| --- | --- | --- | --- | --- |",
    ]
    for i, t in enumerate(tesis, 1):
        detalle = t.motivo + "".join(f" Aviso: {a}" for a in t.avisos)
        cita = f"[{t.describir()}]({t.url})" if t.url else t.describir()
        filas.append(
            f"| {i} | {cita} | {t.organo or ''} | {ESTADOS_TESIS[t.estado]} | {detalle.replace('|', '/')} |"
        )
    return "\n".join(filas) + "\n"


def _markdown(nombre: str, resultados: list[Resultado], fecha: str) -> str:
    filas = [
        f"# Citas de {nombre}",
        "",
        f"Fecha de verificación: {dof(fecha)}. Fuente: leyes-mx (no oficial; sólo el DOF es auténtico).",
        "",
        "| # | Cita | Ley | Estado | Detalle |",
        "| --- | --- | --- | --- | --- |",
    ]
    for i, r in enumerate(resultados, 1):
        c = r.cita
        ley = c.ley.ley.nombre if c.ley.ley else (c.ley.escrito or "?")
        detalle = r.motivo + "".join(f" Aviso: {a}" for a in r.avisos)
        filas.append(
            f"| {i} | {c.describir()} | {ley} | {r.etiqueta_estado} | {detalle.replace('|', '/')} |"
        )
    return "\n".join(filas) + "\n"


def _anotar(
    archivo: str,
    resultados: list[Resultado],
    abrev: dict[str, str],
    *,
    todas: bool,
    tesis: list[CitaTesis] | None = None,
) -> None:
    """Escribe <archivo>.verificado.docx con un comentario de Word por cita con problema."""
    import zipfile

    from .docx import anotar_docx, mapear, notas_de_resultados

    ruta = Path(archivo)
    if ruta.suffix.lower() != ".docx":
        print(f"{archivo}: --anotar sólo funciona con .docx; se omite.", file=sys.stderr)
        return
    with zipfile.ZipFile(ruta) as z:
        largo = len(mapear(z.read("word/document.xml").decode("utf-8")).texto)
    notas, _fuera = notas_de_resultados(resultados, abrev, largo, todas=todas, tesis=tesis or [])
    destino = ruta.with_name(ruta.stem + ".verificado.docx")
    info = anotar_docx(ruta, destino, notas)
    extra = f"; {len(info['sin_ancla'])} sin ancla" if info["sin_ancla"] else ""
    print(f"Comentarios: {info['anotadas']} en {destino}{extra}.", file=sys.stderr)


def cmd_revisar(args: argparse.Namespace) -> int:
    datos = abrir(args.datos)
    abrev = {ley["slug"]: ley["abreviatura"] for ley in datos.catalogo["leyes"]}
    salida_json = []
    hubo_problemas = False
    for archivo in args.archivos:
        if archivo == "-":
            nombre, texto = "<stdin>", sys.stdin.read()
        else:
            nombre, texto = archivo, leer(archivo)
        citas = extraer(texto, ley_por_omision=args.ley)
        resultados = [verificar(c, datos, args.fecha or None) for c in citas]
        tesis = [] if args.sin_tesis else extraer_tesis(texto)
        if args.anotar or args.anotar_todas:
            _anotar(archivo, resultados, abrev, todas=args.anotar_todas, tesis=tesis)
        hubo_problemas |= any(r.estado in PROBLEMAS for r in resultados)
        hubo_problemas |= any(t.estado == "registro_invalido" for t in tesis)
        mostrar = [r for r in resultados if not args.solo_problemas or r.estado != "vigente"]
        tesis_mostrar = [
            t for t in tesis if not args.solo_problemas or t.estado != "enlazada" or t.avisos
        ]
        fecha = args.fecha or hoy_mx().isoformat()
        if args.formato == "json":
            salida_json.append(
                {
                    "archivo": nombre,
                    "fecha": fecha,
                    "citas": [r.como_dict() for r in mostrar],
                    "tesis": [t.como_dict() for t in tesis_mostrar],
                }
            )
            continue
        if args.formato == "markdown":
            print(_markdown(nombre, mostrar, fecha) + _markdown_tesis(tesis_mostrar))
            continue
        for r in mostrar:
            print(_linea(nombre, texto, r, abrev))
            if args.texto and r.texto_vigente:
                print(
                    f"    Texto más reciente del archivo ({dof(r.version_vigente)}):\n      "
                    + r.texto_vigente.replace("\n", "\n      ")
                )
        conteo: dict[str, int] = {}
        for r in resultados:
            conteo[r.etiqueta_estado] = conteo.get(r.etiqueta_estado, 0) + 1
        for t in tesis_mostrar:
            print(_linea_tesis(nombre, texto, t))
        resumen = ", ".join(f"{k}: {v}" for k, v in conteo.items()) or "ninguna"
        linea = f"\n{nombre}: {len(resultados)} cita(s) al {dof(fecha)}. {resumen}."
        if tesis:
            conteo_t: dict[str, int] = {}
            for t in tesis:
                conteo_t[t.estado] = conteo_t.get(t.estado, 0) + 1
            linea += (
                f" Tesis: {len(tesis)} ("
                + ", ".join(f"{ESTADOS_TESIS[k].lower()}: {v}" for k, v in conteo_t.items())
                + ")."
            )
        print(linea)
    if args.formato == "json":
        print(json.dumps(salida_json, ensure_ascii=False, indent=2))
    return 1 if (args.estricto and hubo_problemas) else 0


def cmd_datos(args: argparse.Namespace) -> int:
    destino = Path(args.destino) if args.destino else directorio_por_omision()
    if args.accion == "construir":
        catalogo = construir_desde(args.leyes_mx, destino, args.estatales)
    elif args.accion == "descargar":
        catalogo = descargar_todo(destino, args.url)
    else:
        ruta = destino / "catalogo.json"
        if not ruta.exists():
            print(f"No hay índice en {destino}.")
            return 1
        catalogo = json.loads(ruta.read_text("utf-8"))
    commit = catalogo["leyes_mx"]["commit"][:7]
    print(
        f"Índice en {destino}: {len(catalogo['leyes'])} leyes y reglamentos, "
        f"leyes-mx {commit} ({catalogo['leyes_mx']['fecha']}), generado {catalogo['generado']}."
    )
    for ley in catalogo["leyes"]:
        pend = f"  pendientes: {', '.join(ley['pendientes'])}" if ley["pendientes"] else ""
        print(
            f"  {ley['abreviatura']:<8} {ley['versiones']:>3} versiones "
            f"{ley['primera']} a {ley['ultima']}{pend}"
        )
    return 0


def cmd_evaluar(args: argparse.Namespace) -> int:
    from .evaluacion import evaluar, formatear

    datos = abrir(args.datos)
    reporte = evaluar(Path(args.casos), datos)
    print(json.dumps(reporte, ensure_ascii=False, indent=2) if args.json else formatear(reporte))
    return 0 if reporte["fallos"] == [] or not args.estricto else 1


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="verifica-citas",
        description="Linter de citas legales: detecta citas a artículos de leyes federales "
        "mexicanas y las verifica contra el historial de leyes-mx. No es asesoría legal.",
    )
    p.add_argument("--version", action="version", version=f"verifica-citas {__version__}")
    sub = p.add_subparsers(dest="comando", required=True)

    r = sub.add_parser(
        "revisar", help="Revisa las citas de uno o más documentos (.md, .txt, .docx)."
    )
    r.add_argument("archivos", nargs="+", help="Archivos a revisar; «-» lee la entrada estándar.")
    r.add_argument(
        "--fecha", type=_fecha, default="", help="Fecha de referencia (por omisión, hoy)."
    )
    r.add_argument("--ley", help="Ley por omisión para «esta Ley» o citas sin ley (p. ej. LFT).")
    r.add_argument("--formato", choices=["texto", "json", "markdown"], default="texto")
    r.add_argument("--solo-problemas", action="store_true", help="Oculta las citas vigentes.")
    r.add_argument(
        "--texto", action="store_true", help="Muestra el texto vigente de cada artículo."
    )
    r.add_argument(
        "--estricto",
        action="store_true",
        help="Sale con código 1 si hay citas reformadas, derogadas o inexistentes, "
        "o registros de tesis con formato no válido.",
    )
    r.add_argument(
        "--anotar",
        action="store_true",
        help="Con .docx: escribe <nombre>.verificado.docx con un comentario de Word en cada cita "
        "reformada, derogada, inexistente o no verificable, más un resumen al inicio.",
    )
    r.add_argument(
        "--anotar-todas",
        action="store_true",
        help="Como --anotar, pero comenta también las vigentes.",
    )
    r.add_argument(
        "--sin-tesis",
        action="store_true",
        help="No busca claves ni registros digitales de tesis del SJF.",
    )
    r.add_argument("--datos", help="Directorio del índice (por omisión, la caché).")
    r.set_defaults(func=cmd_revisar)

    d = sub.add_parser("datos", help="Administra el índice de leyes-mx.")
    d.add_argument("accion", choices=["estado", "descargar", "construir"])
    d.add_argument("--destino", help="Directorio del índice (por omisión, la caché).")
    d.add_argument("--url", default=URL_DATOS, help="De dónde descargar (descargar).")
    d.add_argument(
        "--leyes-mx", default=URL_LEYES_MX, help="Copia local o URL git de leyes-mx (construir)."
    )
    d.add_argument("--estatales", help="Copia local de leyes-estatales-mx (construir).")
    d.set_defaults(func=cmd_datos)

    e = sub.add_parser("evaluar", help="Mide la detección contra el conjunto de prueba.")
    e.add_argument("--casos", default="evaluacion/casos.json")
    e.add_argument("--datos", help="Directorio del índice.")
    e.add_argument("--json", action="store_true")
    e.add_argument("--estricto", action="store_true")
    e.set_defaults(func=cmd_evaluar)

    args = p.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
