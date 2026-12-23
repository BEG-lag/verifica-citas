"""Lectura y anotación de .docx sin dependencias.

El lector recorre word/document.xml con un tokenizador (no con un parser XML) y
recuerda, para cada trozo de texto, en qué *run* (``<w:r>``) del XML está. Así
una cita encontrada en el texto se puede anclar a esos runs y convertirse en un
comentario de Word, sin reescribir el resto del documento: el XML original se
conserva byte por byte salvo las marcas que se insertan.

``docs/docx.js`` hace lo mismo en el navegador.
"""

from __future__ import annotations

import html
import re
import zipfile
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

TOKEN = re.compile(r"<(/?)w:(p|r|t|tab|br|cr|noBreakHyphen)\b([^>]*?)(/?)>")
NS_W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
TIPO_COMENTARIOS = "application/vnd.openxmlformats-officedocument.wordprocessingml.comments+xml"
REL_COMENTARIOS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/comments"


@dataclass
class Pieza:
    inicio: int  # posición en el texto extraído
    fin: int
    run: int  # índice en Mapa.runs, o -1 si el texto no está dentro de un run


@dataclass
class Mapa:
    texto: str
    piezas: list[Pieza] = field(default_factory=list)
    runs: list[list[int]] = field(default_factory=list)  # [inicio_xml, fin_xml, profundidad]


def mapear(xml: str) -> Mapa:
    """Texto de un XML de WordprocessingML y la posición de cada trozo en el XML."""
    partes: list[str] = []
    largo = 0
    mapa = Mapa(texto="")
    pila: list[int] = []
    dentro_t = False
    inicio_t = 0
    for m in TOKEN.finditer(xml):
        cierre, nombre, _attrs, vacio = m[1], m[2], m[3], m[4]
        if nombre == "t":
            if cierre:
                if dentro_t:
                    trozo = html.unescape(xml[inicio_t : m.start()])
                    if trozo:
                        run = pila[-1] if pila else -1
                        mapa.piezas.append(Pieza(largo, largo + len(trozo), run))
                        partes.append(trozo)
                        largo += len(trozo)
                dentro_t = False
            elif not vacio:
                dentro_t = True
                inicio_t = m.end()
            continue
        if nombre == "r":
            if cierre:
                if pila:
                    mapa.runs[pila.pop()][1] = m.end()
            elif not vacio:
                mapa.runs.append([m.start(), m.end(), len(pila)])
                pila.append(len(mapa.runs) - 1)
            continue
        if cierre:
            if nombre == "p":
                partes.append("\n")
                largo += 1
            continue
        extra = {"tab": "\t", "br": "\n", "cr": "\n", "noBreakHyphen": "-"}.get(nombre)
        if extra:
            run = pila[-1] if pila else -1
            mapa.piezas.append(Pieza(largo, largo + 1, run))
            partes.append(extra)
            largo += 1
    texto = "".join(partes)
    if texto.endswith("\n"):
        texto = texto[:-1]
    mapa.texto = texto
    return mapa


def leer_docx(ruta: Path | str) -> str:
    """Cuerpo del documento y, al final, notas al pie y notas finales."""
    with zipfile.ZipFile(ruta) as z:
        nombres = set(z.namelist())
        texto = mapear(z.read("word/document.xml").decode("utf-8")).texto
        for extra, titulo in (
            ("word/footnotes.xml", "Notas al pie"),
            ("word/endnotes.xml", "Notas"),
        ):
            if extra in nombres:
                notas = mapear(z.read(extra).decode("utf-8")).texto.strip()
                if notas:
                    texto += f"\n\n[{titulo}]\n{notas}"
    return texto


# ----------------------------------------------------------------- anotación


@dataclass
class Nota:
    """Un comentario: el tramo del texto al que se ancla y sus párrafos."""

    inicio: int
    fin: int
    parrafos: list[str]


_NO_XML = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f]")


def _esc(t: str) -> str:
    return _NO_XML.sub("", html.escape(t, quote=False))


def _comentario(id_: int, parrafos: list[str], fecha: str) -> str:
    cuerpo = "".join(
        f'<w:p><w:r><w:t xml:space="preserve">{_esc(p)}</w:t></w:r></w:p>' for p in parrafos
    )
    return (
        f'<w:comment w:id="{id_}" w:author="verifica-citas" w:date="{fecha}" w:initials="VC">'
        f"{cuerpo}</w:comment>"
    )


_RUN_SIMPLE = re.compile(
    r"(<w:r\b[^>]*>)(<w:rPr>.*?</w:rPr>)?(<w:t\b[^>]*>)([^<]*)(</w:t>)(</w:r>)$", re.S
)


def _indice_escapado(escapado: str, k: int) -> int:
    """Posición en el texto XML (con entidades) del carácter ``k`` del texto ya leído."""
    i = 0
    leidos = 0
    while i < len(escapado) and leidos < k:
        if escapado[i] == "&":
            fin = escapado.find(";", i)
            i = fin + 1 if fin > 0 else i + 1
        else:
            i += 1
        leidos += 1
    return i


def partir_runs(xml: str, cortes: list[int]) -> str:
    """Parte los runs de un solo ``<w:t>`` en las posiciones de texto ``cortes``.

    Así un comentario abarca exactamente la cita y no todo el párrafo. Los runs
    con más contenido (tabuladores, campos, imágenes) se dejan como están.
    """
    for corte in sorted(set(cortes), reverse=True):
        mapa = mapear(xml)
        pieza = next((p for p in mapa.piezas if p.inicio < corte < p.fin and p.run >= 0), None)
        if pieza is None:
            continue
        a, b, _ = mapa.runs[pieza.run]
        m = _RUN_SIMPLE.match(xml[a:b])
        if not m:
            continue
        abre, props, abre_t, texto, cierra_t, cierra = m.groups()
        props = props or ""
        k = _indice_escapado(texto, corte - pieza.inicio)
        abre_t = abre_t if "xml:space" in abre_t else abre_t[:-1] + ' xml:space="preserve">'
        nuevo = (
            f"{abre}{props}{abre_t}{texto[:k]}{cierra_t}{cierra}"
            f"{abre}{props}{abre_t}{texto[k:]}{cierra_t}{cierra}"
        )
        xml = xml[:a] + nuevo + xml[b:]
    return xml


def anotar_xml(xml: str, notas: list[Nota], primer_id: int) -> tuple[str, list[int], list[Nota]]:
    """Inserta las marcas de comentario en document.xml.

    Devuelve el XML nuevo, los ids usados (en el orden de ``notas``) y las notas
    que no se pudieron anclar (texto fuera del cuerpo, en un cuadro de texto, etc.).
    """
    xml = partir_runs(xml, [x for n in notas for x in (n.inicio, n.fin)])
    mapa = mapear(xml)
    inserciones: list[tuple[int, int, str]] = []  # (posición, orden, texto)
    ids: list[int] = []
    sin_ancla: list[Nota] = []
    siguiente = primer_id
    for nota in notas:
        piezas = [
            p for p in mapa.piezas if p.fin > nota.inicio and p.inicio < nota.fin and p.run >= 0
        ]
        if not piezas:
            sin_ancla.append(nota)
            ids.append(-1)
            continue
        a, b = mapa.runs[piezas[0].run], mapa.runs[piezas[-1].run]
        if a[2] != b[2] or a[0] > b[1]:
            sin_ancla.append(nota)
            ids.append(-1)
            continue
        n = siguiente
        siguiente += 1
        ids.append(n)
        inserciones.append((a[0], 1, f'<w:commentRangeStart w:id="{n}"/>'))
        inserciones.append(
            (
                b[1],
                0,
                f'<w:commentRangeEnd w:id="{n}"/><w:r><w:commentReference w:id="{n}"/></w:r>',
            )
        )
    # De atrás hacia adelante, para no mover las posiciones pendientes.
    for pos, _orden, texto in sorted(inserciones, key=lambda x: (x[0], x[1]), reverse=True):
        xml = xml[:pos] + texto + xml[pos:]
    return xml, ids, sin_ancla


def _max_id(xml: str) -> int:
    ids = [int(x) for x in re.findall(r'<w:comment\b[^>]*\bw:id="(\d+)"', xml)]
    return max(ids, default=-1)


def anotar_docx(
    origen: Path | str, destino: Path | str, notas: list[Nota], fecha: str | None = None
) -> dict:
    """Copia ``origen`` a ``destino`` con un comentario de Word por nota."""
    fecha = fecha or datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    with zipfile.ZipFile(origen) as z:
        archivos = {i.filename: z.read(i.filename) for i in z.infolist()}
        orden = [i.filename for i in z.infolist()]
    doc = archivos["word/document.xml"].decode("utf-8")
    comentarios = archivos.get("word/comments.xml", b"").decode("utf-8")
    primer_id = _max_id(comentarios) + 1
    nuevo, ids, sin_ancla = anotar_xml(doc, notas, primer_id)
    bloques = "".join(
        _comentario(i, n.parrafos, fecha) for i, n in zip(ids, notas, strict=True) if i >= 0
    )
    if comentarios:
        autocerrado = re.search(r"<w:comments\b[^>]*?\s*/>", comentarios)
        if autocerrado:  # pandoc deja <w:comments ... /> vacío
            raiz = autocerrado[0][:-2].rstrip() + ">"
            comentarios = (
                comentarios[: autocerrado.start()]
                + raiz
                + bloques
                + "</w:comments>"
                + comentarios[autocerrado.end() :]
            )
        else:
            comentarios = comentarios.replace("</w:comments>", bloques + "</w:comments>")
    else:
        comentarios = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            f'<w:comments xmlns:w="{NS_W}">{bloques}</w:comments>'
        )
        orden.append("word/comments.xml")
        tipos = archivos["[Content_Types].xml"].decode("utf-8")
        if "/word/comments.xml" not in tipos:
            tipos = tipos.replace(
                "</Types>",
                f'<Override PartName="/word/comments.xml" ContentType="{TIPO_COMENTARIOS}"/></Types>',
            )
            archivos["[Content_Types].xml"] = tipos.encode("utf-8")
        rels = archivos["word/_rels/document.xml.rels"].decode("utf-8")
        if REL_COMENTARIOS not in rels:
            usados = set(re.findall(r'Id="([^"]+)"', rels))
            k = 1
            while f"rIdVC{k}" in usados:
                k += 1
            rels = rels.replace(
                "</Relationships>",
                f'<Relationship Id="rIdVC{k}" Type="{REL_COMENTARIOS}" Target="comments.xml"/></Relationships>',
            )
            archivos["word/_rels/document.xml.rels"] = rels.encode("utf-8")
    archivos["word/document.xml"] = nuevo.encode("utf-8")
    archivos["word/comments.xml"] = comentarios.encode("utf-8")
    with zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as z:
        for nombre in orden:
            z.writestr(nombre, archivos[nombre])
    return {"anotadas": sum(1 for i in ids if i >= 0), "sin_ancla": sin_ancla}


def _recortar(texto: str, limite: int = 700) -> str:
    lineas = [
        ln.strip() for ln in texto.splitlines() if ln.strip() and not ln.strip().startswith("*")
    ]
    t = " ".join(lineas)
    return t if len(t) <= limite else t[: t.rfind(" ", 0, limite)] + " …"


def notas_de_resultados(
    resultados: list,
    abreviaturas: dict[str, str],
    largo_cuerpo: int,
    *,
    todas: bool = False,
    tesis: list | tuple = (),
) -> tuple[list[Nota], list]:
    """Un comentario por cita (o grupo de citas) con problema y uno de resumen.

    ``tesis`` son las tesis de ``tesis.extraer_tesis``: se comenta cada una sin
    registro digital, con registro no válido o con avisos (todas, con ``todas``).
    Devuelve las notas y los resultados que caen fuera del cuerpo (notas al pie).
    """
    from .tesis import ESTADOS_TESIS
    from .verificar import dof

    grupos: dict[tuple[int, int], list] = {}
    fuera = []
    for r in resultados:
        if r.cita.inicio >= largo_cuerpo:
            if r.estado != "vigente" or r.comentar or todas:
                fuera.append(r)
            continue
        if r.estado == "vigente" and not r.comentar and not todas:
            continue
        grupos.setdefault((r.cita.inicio, r.cita.fin), []).append(r)
    notas: list[Nota] = []
    for (inicio, fin), rs in grupos.items():
        parrafos: list[str] = []
        for r in rs:
            c = r.cita
            ley = abreviaturas.get(c.ley.slug or "", "") or (
                c.ley.ley.nombre if c.ley.ley else c.ley.escrito
            )
            parrafos.append(f"{r.etiqueta_estado.upper()} · {c.describir()} · {ley}")
            parrafos.append(r.motivo)
            parrafos += [f"Aviso: {a}" for a in r.avisos]
            if r.texto_vigente and r.estado in ("reformado", "derogado"):
                cual = (
                    f"Texto que entra en vigor el {dof(r.vigor_vigente)}"
                    if r.vigor_vigente and r.texto_fecha != r.texto_vigente
                    else "Texto más reciente del archivo"
                )
                parrafos.append(
                    f"{cual} (versión {'del' if r.estatal else 'DOF'} {dof(r.version_vigente)}): "
                    f"{_recortar(r.texto_vigente)}"
                )
        parrafos.append(
            "Revisado con verifica-citas. No constituye opinión legal; sólo "
            + ("el periódico oficial del estado" if any(r.estatal for r in rs) else "el DOF")
            + " es fuente auténtica."
        )
        notas.append(Nota(inicio, fin, parrafos))
    tesis_fuera = []
    for t in tesis:
        problema = t.estado != "enlazada" or bool(t.avisos)
        if t.inicio >= largo_cuerpo:
            if problema or todas:
                tesis_fuera.append(t)
            continue
        if not (problema or todas):
            continue
        parrafos = [
            f"{ESTADOS_TESIS[t.estado].upper()} · {t.describir()}"
            + (f" · {t.organo}" if t.organo else ""),
            t.motivo,
        ]
        parrafos += [f"Aviso: {a}" for a in t.avisos]
        if t.url:
            parrafos.append(f"Ficha en el SJF: {t.url}")
        parrafos.append(
            "verifica-citas revisa el formato de la tesis y la enlaza al SJF; no comprueba que "
            "exista ni lo que dice. No constituye opinión legal."
        )
        notas.append(Nota(t.inicio, t.fin, parrafos))
    if resultados or tesis:
        resumen: list[str] = []
        if resultados:
            conteo: dict[str, int] = {}
            for r in resultados:
                conteo[r.etiqueta_estado] = conteo.get(r.etiqueta_estado, 0) + 1
            resumen += [
                f"verifica-citas: {len(resultados)} cita(s) encontradas. Fecha de referencia: "
                + dof(next((r for r in resultados if not r.cita.fecha), resultados[0]).fecha)
                + ".",
                "; ".join(f"{k}: {v}" for k, v in conteo.items()) + ".",
            ]
        if tesis:
            conteo_t: dict[str, int] = {}
            for t in tesis:
                conteo_t[t.estado] = conteo_t.get(t.estado, 0) + 1
            resumen.append(
                f"Tesis del SJF: {len(tesis)}; "
                + "; ".join(f"{ESTADOS_TESIS[k]}: {v}" for k, v in conteo_t.items())
                + "."
            )
        if fuera:
            resumen.append(
                "En notas al pie (no se anotan ahí): "
                + "; ".join(
                    f"{r.cita.describir()} {abreviaturas.get(r.cita.ley.slug or '', '')}: {r.etiqueta_estado}"
                    for r in fuera
                )
                + "."
            )
        if tesis_fuera:
            resumen.append(
                "Tesis en notas al pie (no se anotan ahí): "
                + "; ".join(f"{t.describir()}: {ESTADOS_TESIS[t.estado]}" for t in tesis_fuera)
                + "."
            )
        resumen.append(
            "Revisa cada comentario contra el texto oficial. No constituye opinión legal."
        )
        notas.insert(0, Nota(0, 1, resumen))
    return notas, fuera
