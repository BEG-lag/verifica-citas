"""Índice de artículos por fecha, construido con el historial git de leyes-mx.

leyes-mx guarda cada versión de una ley como un commit fechado (fecha de autor)
el día de su publicación en el DOF. Este módulo recorre esos commits, divide
cada versión en artículos y guarda, por ley, un JSON compacto:

    {
      "slug": "cff", "titulo": "...", "abreviatura": "CFF",
      "versiones": [{"dof": "2006-05-12", "commit": "e347..."},
                    {"dof": "2026-11-13", "commit": "ee68...", "vigor": "2027-01-01"}, ...],
      "decretos": ["1982-09-30", ...],           # fechas DOF de los decretos de reforma
      "articulos": {"17-a": {"e": "Artículo 17-A.", "t": [[0, 26, 41]]}, ...},
      "textos": ["...", ...]                     # textos distintos, sin repetir
    }

``t`` es una lista de tramos ``[primera_versión, última_versión, texto]``: el
artículo existe con ese texto de la versión ``primera`` a la ``última``
(índices de ``versiones``). Fuera de los tramos el artículo no aparece. El
mismo JSON lo leen la librería y el sitio web. ``r``, con la misma forma, sólo aparece si
el original repite el número en otro artículo.

``vigor`` sólo aparece cuando los transitorios de los decretos de esa versión
fijan una fecha de entrada en vigor posterior a la publicación («entrará en
vigor el 1 de enero de 2027»). Si la versión agrupa varios decretos y sólo
algunos entran en vigor después, ``diferidos`` los enlista. ``excepciones`` avisa
que el transitorio exceptúa alguna disposición de esa fecha.

Los commits que no son del «Diario Oficial» corrigen la copia de leyes-mx, no la
ley: su texto sustituye al de la versión anterior y conserva su fecha DOF.
"""

from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import yaml

from .articulos import articulos_de_ley, clave_de, para_comparar, sin_comentarios_de_imagen

FORMATO = 1
AUTOR_DOF = "Diario Oficial"  # autor de los commits de leyes-mx que son versiones de una ley

_MESES = [
    "enero",
    "febrero",
    "marzo",
    "abril",
    "mayo",
    "junio",
    "julio",
    "agosto",
    "septiembre",
    "octubre",
    "noviembre",
    "diciembre",
]
_FECHA = r"(\d{1,2})[º°o]?\.?\s+de\s+([a-z]+)\s+del?\s+(\d{4})"
_PUBLICADO = re.compile(
    r"^\*?Publicad[oa]\s+en\s+el\s+Diario\s+Oficial\s+de\s+la\s+Federación\s+el\s+" + _FECHA,
    re.IGNORECASE | re.MULTILINE,
)
_VIGOR = re.compile(
    r"(?:presente|este)\s+(?:Decreto|Acuerdo)\b[^.\n]{0,120}?entrará\s+en\s+vigor\s+"
    r"(?:el|a\s+partir\s+del?)\s+(?:día\s+)?" + _FECHA,
    re.IGNORECASE,
)
_EXCEPCION = re.compile(r"\b(?:salvo|excepto|excepci[oó]n(?:es)?)\b", re.IGNORECASE)


class ErrorIndice(RuntimeError):
    pass


def _git(repo: Path, *args: str, entrada: bytes | None = None) -> bytes:
    try:
        r = subprocess.run(
            ["git", "-C", str(repo), *args],
            input=entrada,
            capture_output=True,
            check=True,
            timeout=600,
        )
    except FileNotFoundError as e:  # pragma: no cover - depende del sistema
        raise ErrorIndice("Se necesita git para construir el índice.") from e
    except subprocess.CalledProcessError as e:
        raise ErrorIndice(e.stderr.decode("utf-8", "replace").strip()) from e
    return r.stdout


@dataclass
class _Version:
    commit: str
    dof: str
    blob: str
    correccion: bool = False


def _versiones(repo: Path, slug: str) -> list[_Version]:
    ruta = f"leyes/{slug}.md"
    salida = _git(
        repo,
        "log",
        "--no-merges",
        "--raw",
        "--no-abbrev",
        "--no-renames",
        "--date=short",
        "--format=%x1e%H%x1f%ad%x1f%an%x1f%s",
        "HEAD",
        "--",
        ruta,
    ).decode("utf-8", "replace")
    versiones: list[_Version] = []
    for registro in salida.split("\x1e"):
        registro = registro.strip()
        if not registro:
            continue
        cabeza, _, crudo = registro.partition("\n")
        commit, dof, autor, asunto = cabeza.split("\x1f", 3)
        # Git no acepta fechas anteriores a 1970: la verdadera está en el asunto del commit.
        if dof == "1970-01-01" and (m := re.search(r"DOF (\d\d)-(\d\d)-(\d{4})", asunto)):
            dof = f"{m[3]}-{m[2]}-{m[1]}"
        blob = None
        for linea in crudo.splitlines():
            if linea.startswith(":") and linea.endswith(ruta):
                blob = linea.split()[3]
        if blob and set(blob) != {"0"}:
            versiones.append(
                _Version(commit, dof, blob, correccion=not autor.startswith(AUTOR_DOF))
            )
    versiones.reverse()
    # Dos commits el mismo día: manda el último. Una corrección de la copia no es una
    # versión nueva: sustituye el texto de la anterior y conserva su fecha DOF.
    por_dia: dict[str, _Version] = {}
    previa: str | None = None
    for v in versiones:
        if v.correccion and previa:
            v.dof = previa
        por_dia[v.dof] = v
        previa = v.dof
    return sorted(por_dia.values(), key=lambda v: v.dof)


def _blobs(repo: Path, shas: list[str]) -> list[str]:
    entrada = ("\n".join(shas) + "\n").encode()
    crudo = _git(repo, "cat-file", "--batch", entrada=entrada)
    textos: list[str] = []
    pos = 0
    for _ in shas:
        fin = crudo.index(b"\n", pos)
        cabeza = crudo[pos:fin].split()
        tam = int(cabeza[2])
        textos.append(crudo[fin + 1 : fin + 1 + tam].decode("utf-8", "replace"))
        pos = fin + 1 + tam + 1
    return textos


def _iso(dia: str, mes: str, anio: str) -> str | None:
    mes = mes.lower()
    return f"{anio}-{_MESES.index(mes) + 1:02d}-{int(dia):02d}" if mes in _MESES else None


def entradas_en_vigor(contenido: str) -> dict[str, tuple[str, bool] | None]:
    """Fecha DOF de cada decreto de reforma -> (fecha fija de entrada en vigor, ¿con excepciones?).

    ``None`` si el decreto no difiere su entrada en vigor a una fecha fija.
    """
    salida: dict[str, tuple[str, bool] | None] = {}
    marcas = list(_PUBLICADO.finditer(contenido))
    for i, m in enumerate(marcas):
        publicado = _iso(*m.groups())
        if publicado is None:
            continue
        hasta = marcas[i + 1].start() if i + 1 < len(marcas) else len(contenido)
        v = _VIGOR.search(contenido, m.end(), hasta)
        fecha = _iso(*v.groups()) if v else None
        entrada = None
        if v and fecha and fecha > publicado:
            resto = contenido[v.end() : contenido.find("\n", v.end())]
            entrada = (fecha, bool(_EXCEPCION.search(resto)))
        # Dos decretos el mismo día: sólo se difiere si los dos se difieren.
        if publicado in salida and (salida[publicado] is None or entrada is None):
            entrada = None
        salida[publicado] = entrada
    return salida


def _vigor(versiones: list[_Version], contenidos: list[str], decretos: list[str]) -> list[dict]:
    """``vigor`` y ``diferidos`` de cada versión (vacío si rige desde su publicación)."""
    salida: list[dict] = [{} for _ in versiones]
    for i in range(1, len(versiones)):
        desde, hasta = versiones[i - 1].dof, versiones[i].dof
        entradas = entradas_en_vigor(contenidos[i])
        fechas = {d for d in [*entradas, *decretos] if desde < d <= hasta}
        tarde = {d: e for d in fechas if (e := entradas.get(d)) and e[0] > hasta}
        if not tarde:
            continue
        if len(tarde) == len(fechas):
            salida[i] = {"vigor": max(fecha for fecha, _ in tarde.values())}
            if any(salvo for _, salvo in tarde.values()):
                salida[i]["excepciones"] = True
        else:
            salida[i] = {"diferidos": [{"dof": d, "vigor": tarde[d][0]} for d in sorted(tarde)]}
    return salida


_LEY_INVALIDA = re.compile(
    r"invalidez\s+total\s+de\s+est[ae]|^(?:Ley|C[óo]digo)\s+declarad[ao]\s+inv[áa]lid[ao]"
    r"|invalidez\s+del\s+Decreto\s[^\n]{0,40}?que\s+expidi[óo]\s+est[ae]",
    re.IGNORECASE | re.MULTILINE,
)
_LEY_ABROGADA = re.compile(r"^((?:Ley|C[óo]digo) Abrogad[oa]\b.*)$", re.MULTILINE)
_NOTA_VIGENCIA = re.compile(r"^>\s*Nota con relaci[óo]n a la vigencia de est[ea]", re.MULTILINE)


def _vigencia_de_ley(contenido: str) -> dict | None:
    """Lo que la Cámara anota sobre la ley completa antes del articulado."""
    encabezado = re.split(r"^##+ ", contenido, maxsplit=1, flags=re.MULTILINE)[0]
    encabezado = encabezado[:6000]
    if "recupera su vigencia" in encabezado:
        return None
    if m := _LEY_INVALIDA.search(encabezado):
        fechas = [
            f"{a}-{b}-{d}"
            for d, b, a in re.findall(
                r"notificad[ao][^\n]{0,80}?(\d\d)-(\d\d)-(\d{4})",
                encabezado[max(0, m.start() - 10) :],
            )
        ]
        return {"estado": "invalida", "desde": min(fechas, default="")}
    if m := _LEY_ABROGADA.search(encabezado):
        return {"estado": "nota", "aviso": f"La Cámara de Diputados anota: «{m[1].strip()}»."}
    if _NOTA_VIGENCIA.search(encabezado):
        return {
            "estado": "nota",
            "aviso": "El texto oficial trae una nota sobre la vigencia de todo este ordenamiento. "
            "Léela antes de citarlo.",
        }
    return None


def indexar_ley(repo: Path, slug: str) -> dict:
    versiones = _versiones(repo, slug)
    if not versiones:
        raise ErrorIndice(f"leyes/{slug}.md no tiene versiones en {repo}")
    contenidos = _blobs(repo, [v.blob for v in versiones])
    datos = _indexar(slug, versiones, contenidos, _reformas(repo, slug))
    if por_consolidar := _por_consolidar(repo, slug, versiones[-1].dof):
        datos["por_consolidar"] = por_consolidar
        # De éstos se sabe qué artículos cambian: no hace falta el aviso para toda la ley.
        sabidos = {d["publicada"] for d in por_consolidar}
        datos["decretos"] = [d for d in datos["decretos"] if d not in sabidos]
    primera = articulos_de_ley(contenidos[0])[0]
    rige = str(primera.get("in_force") or "")
    if not primera.get("last_reform_dof") and rige > versiones[0].dof:
        datos["versiones"][0]["vigor"] = rige
    if nota := primera.get("in_force_note"):
        datos["nota_vigor"] = str(nota)
    if publicador := articulos_de_ley(contenidos[-1])[0].get("publisher"):
        datos["publicador"] = str(publicador)
    if vigencia := _vigencia_de_ley(contenidos[-1]):
        datos["vigencia"] = vigencia
    return datos


def _textos_estatales(repo: Path) -> list[Path]:
    """Los textos que se indexan. ``nucleo.json`` enumera los principales de cada entidad.

    El acervo completo tiene miles de leyes: es demasiado para el índice que carga el navegador.
    """
    nucleo = repo / "nucleo.json"
    if nucleo.exists():
        return sorted(repo / ruta for ruta in json.loads(nucleo.read_text("utf-8")))
    return sorted(repo.glob("estados/*/*.md"))


def indexar_estatal(ruta: Path) -> dict:
    """Un ordenamiento estatal, con su fuente y su estado.

    Es un solo texto, salvo que su última reforma aún no rija (``in_force``): entonces
    ``historial/<estado>/<slug>@<fecha>.md`` guarda el que aplica mientras tanto.
    """
    anteriores = sorted(
        (ruta.parents[2] / "historial" / ruta.parent.name).glob(f"{ruta.stem}@*.md")
    )
    contenidos = [p.read_text("utf-8") for p in [*anteriores, ruta]]
    frentes = [articulos_de_ley(c)[0] for c in contenidos]
    front = frentes[-1]
    versiones = [
        _Version(
            commit="", dof=str(f.get("last_reform") or f.get("published") or f["captured"]), blob=""
        )
        for f in frentes
    ]
    datos = _indexar(ruta.stem, versiones, contenidos, [])
    for version in datos["versiones"]:
        version.pop("diferidos", None)
        version.pop("vigor", None)
    if anteriores and front.get("in_force"):
        datos["versiones"][-1]["vigor"] = str(front["in_force"])
    datos["tipo"] = "estatal"
    datos["estado"] = str(front["jurisdiction"])
    datos["abreviatura"] = str(front.get("abbreviation") or datos["titulo"])
    datos["publicada"] = str(front.get("published") or "")
    datos["fuente"] = {
        "texto": str(front["publisher"]),
        "url": str(front["source"]),
        "consultada": str(front["captured"]),
    }
    datos["auditoria"] = _auditoria(front)
    for nota in front.get("article_notes") or []:
        articulo = datos["articulos"][clave_de(f"Artículo {nota['article']}")]
        articulo.setdefault("n", []).append([nota["kind"], nota.get("since", ""), nota["note"]])
    return datos


def _auditoria(front: dict) -> dict:
    """Qué tan al día está un texto estatal, y los avisos que van en cada cita suya."""

    def dmy(iso: object) -> str:
        return "-".join(reversed(str(iso).split("-")))

    reformas = front.get("pending_reforms") or []

    def con_datos(r: dict) -> str:
        rige = "confirma desde cuándo rige"
        if r.get("in_force"):
            rige = f"rige desde el {dmy(r['in_force'])}"
            if excepcion := r.get("exceptions"):
                rige += f"; {excepcion[0].lower()}{excepcion[1:].rstrip('.')}"
        numero = f" {r['decree']}" if r.get("decree") else ""
        return f"decreto{numero} ({r['gazette']}, {dmy(r['published'])}; {rige})"

    estado = str(front.get("audit") or "sin_confirmar")
    dia = dmy(front.get("audit_date") or front["captured"])
    avisos = {
        "coincide": f"Su última reforma es la misma que publicaba el congreso del estado el {dia}.",
        "atrasado": "ATENCIÓN: el congreso del estado ya publica una reforma del "
        f"{dmy(front.get('congress_last_reform') or '')} que este texto no incluye. "
        "Revisa el artículo en la fuente oficial.",
        "sin_confirmar": "No se pudo confirmar su vigencia con el congreso del estado.",
        "mas_reciente": "Es más reciente que la versión que publicaba el congreso del estado "
        f"el {dia}.",
        "publicado": f"El congreso del estado la tenía en su lista de leyes el {dia}.",
        "anual": "Es una ley anual: sólo rige el ejercicio fiscal que dice su título.",
        "invalidado": "La Suprema Corte invalidó el ordenamiento completo.",
        "abrogado": "Puede seguir rigiendo asuntos anteriores, según sus transitorios.",
    }
    if reformas:
        avisos["atrasado"] = (
            "Este texto aún no incluye "
            + ("una reforma ya publicada" if len(reformas) == 1 else "reformas ya publicadas")
            + f": {'; '.join(con_datos(r) for r in reformas)}."
        )
    salida = [avisos.get(estado, avisos["sin_confirmar"])]
    if front.get("superseded_by") == "CNPCF" and estado not in ("abrogado", "invalidado"):
        salida.append(
            "El Código Nacional de Procedimientos Civiles y Familiares sustituye a este código "
            "cuando lo declare el congreso del estado y, a más tardar, el 01-04-2027. Confirma "
            "cuál rige."
        )
        if front.get("superseded_note"):
            salida.append(str(front["superseded_note"]))
    if front.get("audit_note"):
        salida.append(str(front["audit_note"]))
    if front.get("source_note"):
        salida.append(str(front["source_note"]))
    if not (front.get("last_reform") or front.get("published")):
        salida.append(
            f"El documento oficial no dice cuándo se reformó por última vez: la fecha {dia} es la "
            "de consulta."
        )
    datos = {"estado": estado, "avisos": salida}
    if reformas:
        datos["reformas"] = [
            {
                "decreto": (f"{r['decree']} " if r.get("decree") else "")
                + f"del {dmy(r['published'])}",
                "publicada": str(r["published"]),
                **({"rige": str(r["in_force"])} if r.get("in_force") else {}),
                # Sin la lista, no se sabe qué artículos toca.
                **(
                    {"articulos": [clave_de(f"Artículo {a}") for a in r["articles"]]}
                    if r.get("articles")
                    else {}
                ),
            }
            for r in reformas
        ]
    return datos


def _agregar(tramos: list[list[int]], vi: int, ti: int) -> None:
    """Alarga el tramo de ese texto si llegaba a la versión anterior, o abre otro."""
    for tramo in tramos:
        if tramo[1] == vi - 1 and tramo[2] == ti:
            tramo[1] = vi
            return
    tramos.append([vi, vi, ti])


def _indexar(
    slug: str, versiones: list[_Version], contenidos: list[str], reformas: list[str]
) -> dict:
    textos: list[str] = []
    id_texto: dict[str, int] = {}
    articulos: dict[str, dict] = {}
    front: dict = {}
    for vi, contenido in enumerate(contenidos):
        front, arts = articulos_de_ley(contenido)
        for a in arts:
            igual = para_comparar(a.texto)
            if igual not in id_texto:
                id_texto[igual] = len(textos)
                textos.append("")
            ti = id_texto[igual]
            # La versión más reciente es la que lleva la marca de imagen o su transcripción.
            textos[ti] = sin_comentarios_de_imagen(a.texto)
            entrada = articulos.setdefault(a.clave, {"e": a.etiqueta, "t": []})
            entrada["e"] = a.etiqueta
            _agregar(entrada["t"], vi, ti)
            for otro in a.repetidos:
                igual = para_comparar(otro)
                if igual not in id_texto:
                    id_texto[igual] = len(textos)
                    textos.append(sin_comentarios_de_imagen(otro))
                if id_texto[igual] != ti:
                    _agregar(entrada.setdefault("r", []), vi, id_texto[igual])
    return {
        "formato": FORMATO,
        "slug": slug,
        "titulo": str(front.get("title") or ""),
        "abreviatura": str(front.get("abbreviation") or slug.upper()),
        "tipo": str(front.get("kind") or "ley"),
        "publicada": str(front.get("published_dof") or ""),
        "ultima_reforma": str(front.get("last_reform_dof") or ""),
        "versiones": [
            {"dof": v.dof, "commit": v.commit, **extra}
            for v, extra in zip(versiones, _vigor(versiones, contenidos, reformas), strict=True)
        ],
        "decretos": reformas,
        "articulos": articulos,
        "textos": textos,
    }


def _reformas(repo: Path, slug: str) -> list[str]:
    try:
        crudo = _git(repo, "show", f"HEAD:data/reformas/{slug}.json")
    except ErrorIndice:
        return []
    datos = json.loads(crudo)
    fechas = sorted({d["dof_date"] for d in datos.get("decrees", []) if d.get("dof_date")})
    return fechas


def _por_consolidar(repo: Path, slug: str, ultima: str) -> list[dict]:
    """Decretos ya publicados que el texto aún no incluye, con los artículos que cambian.

    Están en ``data/pendientes.yml`` de leyes-mx. En cuanto hay una versión de esa fecha, el
    decreto deja de contar.
    """
    try:
        crudo = _git(repo, "show", "HEAD:data/pendientes.yml")
    except ErrorIndice:
        return []
    salida = []
    for d in yaml.safe_load(crudo) or []:
        publicada = str(d["published"])
        if slug not in d["laws"] or publicada <= ultima:
            continue
        salida.append(
            {
                "decreto": f"del DOF {'-'.join(reversed(publicada.split('-')))}",
                "publicada": publicada,
                "rige": str(d["in_force"]),
                **({"nota": d["in_force_note"]} if d.get("in_force_note") else {}),
                "articulos": [clave_de(f"Artículo {a}") for a in d["laws"][slug]],
            }
        )
    return salida


def leyes_del_catalogo(repo: Path) -> list[str]:
    datos = yaml.safe_load(_git(repo, "show", "HEAD:catalog.yml")) or {}
    return [ley["slug"] for ley in datos.get("laws", [])]


def construir(
    repo: Path, destino: Path, slugs: list[str] | None = None, estatales: Path | None = None
) -> dict:
    """Construye ``destino/leyes/<slug>.json`` y ``destino/catalogo.json``."""
    repo = Path(repo)
    destino = Path(destino)
    (destino / "leyes").mkdir(parents=True, exist_ok=True)
    cabeza = _git(repo, "rev-parse", "HEAD").decode().strip()
    fecha_cabeza = _git(repo, "log", "-1", "--format=%cs", "HEAD").decode().strip()
    leyes = []
    locales = _textos_estatales(Path(estatales)) if estatales else []
    for slug in [*(slugs or leyes_del_catalogo(repo)), *locales]:
        if isinstance(slug, Path):
            datos = indexar_estatal(slug)
            slug = datos["slug"]
        else:
            datos = indexar_ley(repo, slug)
        ruta = destino / "leyes" / f"{slug}.json"
        ruta.write_text(
            json.dumps(datos, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
        )
        ultima = datos["versiones"][-1]["dof"]
        pendientes = sorted(
            {d for d in datos["decretos"] if d > ultima}
            | {d["publicada"] for d in datos.get("por_consolidar", [])}
        )
        leyes.append(
            {
                "slug": slug,
                "titulo": datos["titulo"],
                "abreviatura": datos["abreviatura"],
                "tipo": datos["tipo"],
                **({"estado": datos["estado"]} if "estado" in datos else {}),
                "versiones": len(datos["versiones"]),
                "primera": datos["versiones"][0]["dof"],
                "ultima": ultima,
                "pendientes": pendientes,
                "articulos": sum(
                    1
                    for a in datos["articulos"].values()
                    if a["t"][-1][1] == len(datos["versiones"]) - 1
                ),
                "bytes": ruta.stat().st_size,
            }
        )
    catalogo = {
        "formato": FORMATO,
        "generado": datetime.now(UTC).date().isoformat(),
        "leyes_mx": {"commit": cabeza, "fecha": fecha_cabeza},
        "leyes": leyes,
    }
    from importlib import resources

    nombres = resources.files("verifica_citas").joinpath("datos/leyes.json").read_text("utf-8")
    (destino / "nombres.json").write_text(
        json.dumps(json.loads(nombres), ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )
    from .extraer import patrones

    (destino / "patrones.json").write_text(
        json.dumps(patrones(), ensure_ascii=False, indent=1), encoding="utf-8"
    )
    (destino / "catalogo.json").write_text(
        json.dumps(catalogo, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    return catalogo
