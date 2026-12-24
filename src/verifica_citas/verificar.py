"""Verificación de cada cita contra el índice de leyes-mx en una fecha.

Estados posibles:

* ``vigente``: el artículo (o la fracción, inciso o apartado citado) existe en la
  fecha y su texto no ha cambiado desde entonces.
* ``reformado``: existía en la fecha, pero una versión posterior cambió su texto
  o lo derogó.
* ``derogado``: en la fecha dice «Se deroga» o ya no aparece en la ley.
* ``invalido``: la Suprema Corte declaró inválido el artículo o la ley completa, según la nota
  del propio texto.
* ``no_existe``: la ley no tiene ese artículo (o esa fracción) en la fecha.
* ``no_cubierta``: la ley no está en el corpus, no hay versión para esa fecha o el artículo es de una
  reforma estatal que el texto aún no incluye.
* ``sin_ley``: no se pudo saber de qué ley es la cita.

Una reforma publicada que todavía no entra en vigor no cambia el resultado: se
verifica contra el texto anterior y el motivo dice desde cuándo rige el nuevo.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field, replace
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from .articulos import (
    apartado,
    derogacion_dudosa,
    derogado_dof,
    esta_derogado,
    fracciones,
    incisos,
    invalidez,
    quitar_notas,
    unidad_derogada,
)
from .extraer import Cita
from .texto import doblar, romano_a_entero

ESTADOS = {
    "vigente": "Sin reforma posterior registrada",
    "reformado": "Reformado después de la fecha",
    "derogado": "Aparece como derogado",
    "invalido": "Invalidado por la Suprema Corte",
    "no_existe": "No está en el texto consultado",
    "no_cubierta": "Fuera del archivo",
    "sin_ley": "Ley no identificada",
}

# El artículo está, pero el texto no incluye una reforma ya publicada que pudo cambiarlo.
FALTA_REFORMA = "Al texto le falta una reforma"
# Avisos que ponen en duda el propio texto: la etiqueta también lo dice. Si hay varios, gana el último.
DUDAS = (
    ("La Suprema Corte declaró inválid", "Una parte está invalidada"),
    ("El texto del archivo trae más de un artículo", "Hay más de un artículo con ese número"),
    ("Una nota del propio texto dice que el artículo", "Una nota dice que se derogó"),
)

# «Ley de Ingresos de la Federación para el Ejercicio Fiscal de 2027»
EJERCICIO = re.compile(r"ejercicio\s+fiscal\s+(?:del?\s+)?(?:a[ñn]o\s+)?(20\d\d)", re.IGNORECASE)

REPO_LEYES = "https://github.com/BEG-lag/leyes-mx"


def hoy_mx() -> date:
    return datetime.now(ZoneInfo("America/Mexico_City")).date()


def dof(fecha: str) -> str:
    """``2026-04-09`` -> ``09-04-2026``, como cita el DOF."""
    a, m, d = fecha.split("-")
    return f"{d}-{m}-{a}"


class Datos:
    """Índice construido por ``indice.construir`` (directorio con catalogo.json y leyes/)."""

    def __init__(self, directorio: Path | str) -> None:
        self.directorio = Path(directorio)
        ruta = self.directorio / "catalogo.json"
        if not ruta.exists():
            raise FileNotFoundError(
                f"No hay índice en {self.directorio}. Ejecuta `verifica-citas datos descargar` "
                "o `verifica-citas datos construir --leyes-mx RUTA`."
            )
        self.catalogo = json.loads(ruta.read_text("utf-8"))
        self._leyes: dict[str, dict] = {}

    def tiene(self, slug: str) -> bool:
        return any(ley["slug"] == slug for ley in self.catalogo["leyes"])

    def ley(self, slug: str) -> dict:
        if slug not in self._leyes:
            ruta = self.directorio / "leyes" / f"{slug}.json"
            self._leyes[slug] = json.loads(ruta.read_text("utf-8"))
        return self._leyes[slug]


@dataclass
class Resultado:
    cita: Cita
    estado: str
    motivo: str
    avisos: list[str] = field(default_factory=list)
    rotulo: str | None = None  # etiqueta más precisa que la del estado
    comentar: bool = False  # en Word, aunque esté vigente
    estatal: bool = False  # sale en el periódico oficial de su estado, no en el DOF
    fecha: str = ""  # fecha de la verificación (AAAA-MM-DD)
    version_fecha: str | None = None  # DOF de la versión aplicable en la fecha
    version_vigente: str | None = None  # la más reciente del archivo
    vigor_vigente: str | None = None  # si esa versión aún no rige hoy, desde cuándo
    derogado_desde: str | None = None  # fecha DOF del decreto que derogó, o de la versión
    derogado_version: str | None = None  # versión del archivo en la que aparece derogado
    texto_fecha: str | None = None  # texto del artículo en la fecha
    texto_vigente: str | None = None  # texto del artículo en la versión más reciente
    etiqueta_ley: str | None = None  # "Artículo 17-A."
    enlace: str | None = None
    sugerencias: list[str] = field(default_factory=list)

    @property
    def etiqueta_estado(self) -> str:
        return self.rotulo or ESTADOS[self.estado]

    def como_dict(self) -> dict:
        c = self.cita
        return {
            "cita": c.texto,
            "inicio": c.inicio,
            "fin": c.fin,
            "ley": c.ley.slug,
            "ley_nombre": c.ley.ley.nombre if c.ley.ley else c.ley.escrito,
            "ley_escrita": c.ley.escrito,
            "articulo": c.articulo,
            "etiqueta": c.etiqueta,
            "fraccion": c.fraccion,
            "inciso": c.inciso,
            "apartado": c.apartado,
            "parrafo": c.parrafo,
            "en_rango": c.en_rango,
            "estado": self.estado,
            "estado_texto": self.etiqueta_estado,
            "motivo": self.motivo,
            "avisos": self.avisos,
            "fecha": self.fecha,
            "version_fecha": self.version_fecha,
            "version_vigente": self.version_vigente,
            "vigor_vigente": self.vigor_vigente,
            "derogado_desde": self.derogado_desde,
            "texto_fecha": self.texto_fecha,
            "texto_vigente": self.texto_vigente,
            "enlace": self.enlace,
            "sugerencias": self.sugerencias,
        }


def base_etiqueta(cita: Cita) -> str:
    """``123-A`` -> ``123``; ``21 Bis A`` -> ``21 Bis``."""
    return re.sub(r"[\s-]\S+$", "", cita.etiqueta)


def _elegir_repetido(ley: dict, art: dict, ti: int, vi: int, cita: Cita) -> tuple[int, dict, int]:
    """El texto original trae dos artículos con el mismo número: el que tenga lo citado.

    Se prefiere el primero; otro sólo si el primero está derogado o no tiene la fracción.
    También dice cuántos no están derogados.
    """
    tramos = [t for t in art["r"] if t[0] <= vi <= t[1]]
    vivos = [t for t in [ti, *(t[2] for t in tramos)] if not esta_derogado(ley["textos"][t])]
    completos = [t for t in vivos if _unidad(ley["textos"][t], cita)[0] is not None]
    elegido = (completos or vivos or [ti])[0]
    if elegido == ti:
        return ti, art, len(vivos)
    return elegido, {"e": art["e"], "t": [t for t in tramos if t[2] == elegido]}, len(vivos)


def _texto_en(art: dict, vi: int) -> int | None:
    for desde, hasta, ti in art["t"]:
        if desde <= vi <= hasta:
            return ti
    return None


def version_en(versiones: list[dict], fecha: str) -> int:
    """Índice de la versión que regía en ``fecha`` (AAAA-MM-DD).

    Cuenta la entrada en vigor cuando los transitorios la difieren a una fecha fija.
    """
    return max(
        (i for i, v in enumerate(versiones) if max(v["dof"], v.get("vigor", "")) <= fecha),
        default=0,
    )


def _recortar(texto: str, cita: Cita, apartado_primero: bool) -> tuple[str | None, str | None]:
    unidad = texto
    pasos = ["apartado", "fraccion"] if apartado_primero else ["fraccion", "apartado"]
    for paso in pasos:
        if paso == "apartado" and cita.apartado:
            seg = apartado(unidad, cita.apartado)
            if seg is None:
                return None, f"apartado {cita.apartado}"
            unidad = seg
        if paso == "fraccion" and cita.fraccion:
            clave = cita.fraccion.lower().replace(" ", "-")
            fr = fracciones(unidad)
            if clave not in fr:
                return None, f"fracción {cita.fraccion}"
            unidad = fr[clave]
    if cita.inciso:
        inc = incisos(unidad)
        if cita.inciso not in inc:
            return None, f"inciso {cita.inciso})"
        unidad = inc[cita.inciso]
    return unidad, None


def _unidad(texto: str, cita: Cita) -> tuple[str | None, str | None]:
    """Recorta el texto a lo citado. Devuelve (texto, qué faltó).

    Con apartado y fracción se prueba primero el apartado como división del
    artículo (art. 123, apartado A, fracción IV) y luego como división de la
    fracción (CFF art. 28, fracción I, apartado B).
    """
    unidad, falta = _recortar(texto, cita, True)
    if unidad is None and cita.apartado and cita.fraccion:
        otra, _ = _recortar(texto, cita, False)
        if otra is not None:
            return otra, None
    return unidad, falta


def _que(cita: Cita) -> str:
    if cita.inciso:
        return f"el inciso {cita.inciso})"
    if cita.fraccion:
        return f"la fracción {cita.fraccion}"
    if cita.apartado:
        return f"el apartado {cita.apartado}"
    return "el artículo"


def _ancla(etiqueta: str) -> str:
    """Ancla de GitHub para un encabezado: ``Artículo 17-A.`` -> ``artículo-17-a``."""
    t = etiqueta.strip().lower()
    t = re.sub(r"[^\w\- ]", "", t)
    return t.replace(" ", "-")


def _rango_fracciones(texto: str) -> str:
    claves = [k for k in fracciones(texto) if "-" not in k]
    if not claves:
        return "no está dividido en fracciones"
    if len(claves) == 1:
        return f"sólo tiene la fracción {claves[0].upper()}"
    return f"tiene fracciones {claves[0].upper()} a {claves[-1].upper()}"


def verificar(cita: Cita, datos: Datos, fecha: date | str | None = None) -> Resultado:
    r = _verificar(cita, datos, fecha)
    # El aviso de reformas sin versión propia sobra si versiones posteriores ya
    # confirman el resultado: el artículo no existe en ninguna, o sigue derogado.
    confirmado = (r.estado == "no_existe" and "ninguna versión" in r.motivo) or (
        r.estado == "derogado"
        and r.version_fecha != r.version_vigente
        and r.texto_vigente is not None
        and esta_derogado(r.texto_vigente)
    )
    if confirmado:
        r.avisos = [a for a in r.avisos if not a.startswith("Entre la versión DOF")]
    slug = cita.ley.slug
    if r.estado == "vigente" and not r.rotulo:
        for inicio, rotulo in DUDAS:
            if any(a.startswith(inicio) for a in r.avisos):
                r.rotulo = rotulo
    if slug and datos.tiene(slug) and (fuente := datos.ley(slug).get("fuente")):
        _como_estatal(r, fuente, datos.ley(slug)["auditoria"])
    elif r.estado == "vigente" and any(a.startswith("Hay reformas publicadas") for a in r.avisos):
        r.rotulo = FALTA_REFORMA
    if slug and datos.tiene(slug):
        _recien_publicado(r, datos.ley(slug))
    if r.estado == "no_cubierta":
        r.motivo += " La cita no se verificó."
    return r


_FEMENINAS = ("Suprema", "Secretaría", "Consejería", "Gaceta", "Dirección", "Legislatura")


def _con_articulo(publicador: str) -> str:
    return ("la " if publicador.startswith(_FEMENINAS) else "el ") + publicador


def _puede_haber_cambiado(r: Resultado, auditoria: dict) -> bool:
    """Si a un texto atrasado le falta una reforma que toca lo citado, y el aviso que lo dice."""
    reformas = auditoria.get("reformas")
    if not reformas:
        if auditoria["estado"] == "atrasado" and r.estado == "vigente":
            r.rotulo = FALTA_REFORMA
        return auditoria["estado"] == "atrasado"
    etiqueta = r.cita.etiqueta
    tocan = [x for x in reformas if r.cita.articulo in x.get("articulos", [])]
    for x in tocan:
        desde = f", desde el {dof(x['rige'])}" if x.get("rige", "") > r.fecha else ""
        r.avisos.append(
            f"ATENCIÓN: el decreto {x['decreto']} cambia, agrega o deroga el artículo {etiqueta}{desde}. "
            "Léelo ahí antes de citarlo."
        )
    # Sin fecha de entrada en vigor, cuenta la de publicación.
    rige = min((x.get("rige") or x["publicada"] for x in tocan), default="")
    if r.estado in ("vigente", "no_existe") and tocan:
        if rige <= r.fecha:
            # El texto que rige en esa fecha no está en el archivo: ni vigente ni inexistente.
            r.estado = "no_cubierta"
            r.motivo += " Una reforma ya publicada lo cambia, agrega o deroga, y este texto aún no la incluye."
            r.rotulo = "Hay una reforma que este texto no incluye"
        elif r.estado == "vigente" and rige <= hoy_mx().isoformat():
            r.estado = "reformado"
            r.motivo = (
                f"Estaba en el texto del {dof(r.fecha)}, pero una reforma ya publicada lo cambia desde el "
                f"{dof(rige)}."
            )
        elif r.estado == "vigente":
            r.rotulo = f"Una reforma lo cambia el {dof(rige)}"
    if not tocan and all("articulos" in x for x in reformas):
        decretos = "El decreto no menciona" if len(reformas) == 1 else "Los decretos no mencionan"
        r.avisos.append(f"{decretos} el artículo {etiqueta}.")
        return False
    if r.estado == "vigente" and not tocan:
        r.rotulo = FALTA_REFORMA
    return True


def _recien_publicado(r: Resultado, ley: dict) -> None:
    """Una ley federal nueva, o una reforma que la Cámara de Diputados aún no consolida."""
    if not r.version_fecha:
        return
    primera = ley["versiones"][0]
    rige = primera.get("vigor", "")
    if r.version_fecha == primera["dof"] and r.fecha < rige:
        r.avisos.insert(
            0,
            f"La ley se publicó el {dof(primera['dof'])} y entra en vigor el {dof(rige)}: el "
            f"{dof(r.fecha)} todavía no regía.",
        )
        if r.estado == "vigente":
            r.rotulo = f"Entra en vigor el {dof(rige)}"
    if ley.get("nota_vigor") and r.version_fecha == primera["dof"]:
        r.avisos.append(ley["nota_vigor"])
    if ley.get("publicador"):
        r.avisos.append(
            f"Texto tomado del {ley['publicador']}: la Cámara de Diputados todavía no publica el suyo."
        )
    reformas = ley.get("por_consolidar", [])
    if tocan := [x for x in reformas if r.cita.articulo in x["articulos"]]:
        r.comentar = _puede_haber_cambiado(r, {"estado": "atrasado", "reformas": tocan})
        r.avisos += [x["nota"] for x in tocan if x.get("nota")]
    elif reformas:
        r.avisos += [
            f"El decreto {x['decreto']} reforma esta ley y no menciona el artículo {r.cita.etiqueta}."
            for x in reformas
        ]


def _como_estatal(r: Resultado, fuente: dict, auditoria: dict) -> None:
    """Un texto estatal sale en el periódico oficial de su estado, no en el DOF, y no tiene
    historial. Se dice de dónde viene en cada cita."""
    r.motivo = r.motivo.replace("El archivo de leyes-mx tiene", "El archivo tiene")
    r.motivo = r.motivo.replace("versión DOF ", "versión del ").replace("(DOF ", "(")
    # Sólo hay una versión de cada texto estatal.
    r.motivo = r.motivo.replace("en ninguna versión del archivo", "en el texto del archivo")
    r.motivo = re.sub(
        r"ya aparecía (derogad[oa]) en la versión más antigua del archivo",
        r"aparece \1 en el texto del archivo",
        r.motivo,
    )
    r.avisos = [a.replace("versión DOF ", "versión del ").replace("(DOF ", "(") for a in r.avisos]
    r.avisos.append(
        f"Texto estatal consolidado por {_con_articulo(fuente['texto'])}, con corte al "
        f"{dof(fuente['consultada'])}. Confirma en el periódico oficial del estado que no haya "
        "reformas posteriores."
    )
    r.avisos += auditoria["avisos"]
    if auditoria["estado"] == "abrogado" and r.estado in ("vigente", "reformado"):
        r.estado = "derogado"
        r.motivo = "El ordenamiento completo está abrogado."
        r.rotulo = "Aparece como abrogado"
    if auditoria["estado"] == "invalidado" and r.estado in ("vigente", "reformado"):
        r.estado = "invalido"
        r.motivo = "La Suprema Corte declaró inválido el ordenamiento completo."
    # Un texto atrasado se comenta en Word aunque el artículo exista: pudo cambiar.
    r.comentar = _puede_haber_cambiado(r, auditoria) or r.comentar
    r.estatal = True


def _verificar(cita: Cita, datos: Datos, fecha: date | str | None = None) -> Resultado:
    hoy = hoy_mx()
    if cita.fecha:
        fecha = cita.fecha
    if fecha is None or fecha == "":
        fecha_d = hoy
    elif isinstance(fecha, str):
        fecha_d = date.fromisoformat(fecha)
    else:
        fecha_d = fecha
    f = fecha_d.isoformat()
    r = Resultado(cita=cita, estado="no_cubierta", motivo="", fecha=f)
    tipo = cita.ley.tipo
    if tipo == "sin_ley":
        r.estado, r.motivo = "sin_ley", cita.ley.motivo
        return r
    if tipo == "fuera" and cita.ley.ley.ambigua:
        r.estado, r.motivo = "sin_ley", f"«{cita.ley.escrito}»: {cita.ley.ley.nota}"
        return r
    if tipo == "fuera":
        r.motivo = f"{cita.ley.ley.nombre}: no está en el archivo."
        if cita.ley.ley.nota:
            r.motivo += " " + cita.ley.ley.nota
        return r
    if tipo == "desconocida":
        r.motivo = f"«{cita.ley.escrito}»: {cita.ley.motivo}"
        return r
    slug = cita.ley.slug
    if not datos.tiene(slug):
        r.motivo = f"{cita.ley.ley.nombre}: falta en el índice."
        return r
    if cita.ley.aviso:
        r.avisos.append(cita.ley.aviso)
    ley = datos.ley(slug)
    if "distrito federal" in doblar(cita.ley.escrito) and "distrito federal" not in doblar(
        ley["titulo"]
    ):
        r.comentar = True
        r.avisos.append(
            "La cita dice «Distrito Federal» y el texto es el de la ley actual de la Ciudad de "
            "México. Si se refiere a una ley anterior ya abrogada, el artículo puede ser otro."
        )
    versiones = [v["dof"] for v in ley["versiones"]]
    if cita.anio and cita.anio < int((ley.get("publicada") or versiones[0])[:4]):
        r.motivo = (
            f"La cita es de la ley de {cita.anio} y la del archivo es de "
            f"{(ley.get('publicada') or versiones[0])[:4]}: es otra ley con el mismo nombre."
        )
        return r
    if cita.hasta and f in versiones:
        # «vigente hasta el 30 de noviembre de 2012», día en que se publicó la reforma: el anterior.
        f = (date.fromisoformat(f) - timedelta(days=1)).isoformat()
        r.fecha = f
    ultima = len(versiones) - 1
    r.version_vigente = versiones[ultima]
    if ley["versiones"][ultima].get("vigor", "") > hoy.isoformat():
        r.vigor_vigente = ley["versiones"][ultima]["vigor"]

    def vdof(i: int) -> str:
        vigor = ley["versiones"][i].get("vigor")
        return dof(versiones[i]) + (f" (en vigor desde el {dof(vigor)})" if vigor else "")

    def desde_cuando(i: int, derogado: str) -> str:
        """Fecha del decreto, si la nota de la Cámara la da y cae en esa versión."""
        real = derogado_dof(derogado)
        if real and (real > versiones[i] or (i > 0 and real <= versiones[i - 1])):
            real = None
        r.derogado_version = versiones[i]
        r.derogado_desde = real or (versiones[i] if i > 0 else None)
        if real and real != versiones[i]:
            return f"el DOF {dof(real)}"
        return ("el DOF " if real else "la versión DOF ") + vdof(i)

    abrev = ley["abreviatura"]
    masculino = ley["titulo"].startswith("Código")
    de_ley = ("del " if masculino else "de la ") + abrev
    la_ley = ("el " if masculino else "la ") + abrev
    if cita.ley.ley.vigor_desde and f < cita.ley.ley.vigor_desde:
        r.motivo = (
            f"El {dof(f)} todavía regía la ley anterior del mismo nombre. "
            + (cita.ley.ley.antes or "")
        ).strip()
        return r
    if f < versiones[0]:
        r.motivo = (
            f"El archivo de leyes-mx tiene {la_ley} desde la versión DOF {dof(versiones[0])}; "
            f"no hay texto para el {dof(f)}."
        )
        if cita.ley.ley.antes:
            r.motivo += " " + cita.ley.ley.antes
        return r
    publicada = max(i for i, d in enumerate(versiones) if d <= f)
    vi = version_en(ley["versiones"], f)
    r.version_fecha = versiones[vi]
    diferidos = [
        (d["dof"], d["vigor"])
        for i, v in enumerate(ley["versiones"][: vi + 1])
        for d in [*v.get("diferidos", []), *([v] if i and v.get("vigor") else [])]
        if d["vigor"] > f
    ]
    if diferidos:
        r.avisos.append(
            f"El texto usado ya incluye reformas que el {dof(f)} no estaban en vigor: "
            + ", ".join(f"DOF {dof(d)} (en vigor desde el {dof(v)})" for d, v in diferidos)
            + "."
        )
    if any(v.get("excepciones") for v in ley["versiones"][vi + 1 : publicada + 1]):
        r.avisos.append(
            f"La reforma publicada en el DOF {dof(versiones[publicada])} difiere su entrada en vigor "
            "con excepciones; revisa sus transitorios."
        )
    pendientes = [d for d in ley["decretos"] if versiones[publicada] < d <= f]
    if pendientes:
        if publicada == ultima:
            r.avisos.append(
                f"Hay reformas publicadas después de la versión más reciente del archivo "
                f"(DOF {dof(versiones[ultima])}) que aún no están consolidadas: DOF "
                + ", ".join(dof(d) for d in pendientes)
                + ". El texto mostrado no las refleja."
            )
        else:
            r.avisos.append(
                f"Entre la versión DOF {dof(versiones[publicada])} y el {dof(f)} se publicaron reformas "
                "sin versión propia en el archivo (DOF "
                + ", ".join(dof(d) for d in pendientes)
                + "). El texto en la fecha puede no reflejarlas."
            )
    if cita.fecha:
        r.avisos.append(
            f"Se verificó al {dof(f)} porque la cita indica la ley vigente en esa fecha, "
            "no en la fecha del documento."
        )
    if cita.parrafo:
        r.avisos.append(f"El {cita.parrafo} no se verifica por separado; revisa el texto.")
    if cita.en_rango:
        r.avisos.append("Artículo incluido por un rango («artículos X a Y»).")

    art = ley["articulos"].get(cita.articulo)
    if art is None and cita.alterna and (base := ley["articulos"].get(cita.alterna)):
        # «artículo 123 A»: no hay un 123-A, pero el 123 tiene un apartado A.
        letra = cita.articulo.rsplit("-", 1)[1].upper()
        ti = _texto_en(base, vi)
        if ti is not None and not cita.apartado and apartado(ley["textos"][ti], letra) is not None:
            r.avisos.append(
                f"No hay artículo {cita.etiqueta}; se leyó como el artículo {base_etiqueta(cita)}, "
                f"apartado {letra}."
            )
            cita = replace(
                cita, articulo=cita.alterna, etiqueta=base_etiqueta(cita), apartado=letra
            )
            r.cita, art = cita, base
    if art is None:
        r.estado = "no_existe"
        numero = cita.articulo.split("-")[0]
        r.sugerencias = [
            ley["articulos"][k]["e"].rstrip(".")
            for k in ley["articulos"]
            if k.split("-")[0] == numero and k != cita.articulo
        ][:6]
        r.motivo = f"{la_ley[0].upper() + la_ley[1:]} no tiene artículo {cita.etiqueta} en ninguna versión del archivo."
        if r.sugerencias:
            r.motivo += " Existen: " + ", ".join(r.sugerencias) + "."
        return r

    r.etiqueta_ley = art["e"]
    # Avisos propios del artículo: [clase, desde, texto] (``article_notes`` en leyes-estatales-mx).
    notas = art.get("n", [])
    ti_vigente = _texto_en(art, ultima)
    if ti_vigente is not None:
        r.texto_vigente = ley["textos"][ti_vigente]
        commit = ley["versiones"][ultima]["commit"]
        r.enlace = f"{REPO_LEYES}/blob/{commit}/leyes/{slug}.md#{_ancla(art['e'])}"
        if "fuente" in ley:  # estatal: no está en leyes-mx, sino en la Suprema Corte
            r.enlace = ley["fuente"]["url"]
    ti = _texto_en(art, vi)
    if ti is None:
        despues = [d for d, _, _ in art["t"] if d > vi]
        if despues:
            r.estado = "no_existe"
            r.motivo = (
                f"El {dof(f)} {la_ley} no tenía artículo {cita.etiqueta}: aparece a partir "
                f"de la versión DOF {vdof(despues[0])}."
            )
        else:
            fin = max(h for _, h, _ in art["t"])
            r.estado = "derogado"
            r.rotulo = "Ya no aparece en el texto"
            r.motivo = (
                f"El artículo {cita.etiqueta} {de_ley} dejó de aparecer en la versión "
                f"DOF {dof(versiones[fin + 1])}."
            )
        return r
    if any(t[0] <= vi <= t[1] for t in art.get("r", [])):
        primero = ti
        ti, art, vivos = _elegir_repetido(ley, art, ti, vi, cita)
        if vivos > 1 or ti != primero:
            r.comentar = True
            r.avisos.append(
                f"El texto del archivo trae más de un artículo con el número {cita.etiqueta}. "
                "Confirma a cuál se refiere la cita."
            )
        if ti_vigente is not None:
            otro = _texto_en(art, ultima)
            r.texto_vigente = ley["textos"][ti_vigente if otro is None else otro]
    texto = ley["textos"][ti]
    r.texto_fecha = texto
    if contradicen := [t for clase, _, t in notas if clase == "contradiccion"]:
        r.rotulo = "Las fuentes se contradicen"
        r.motivo = contradicen[0]
        r.comentar = True
        return r
    if esta_derogado(texto):
        desde = vi
        while desde > 0:
            previo = _texto_en(art, desde - 1)
            if previo is None or not esta_derogado(ley["textos"][previo]):
                break
            desde -= 1
        r.estado = "derogado"
        r.motivo = (
            f"El artículo {cita.etiqueta} {de_ley} está derogado (dice «Se deroga») "
            f"desde {desde_cuando(desde, ley['textos'][_texto_en(art, desde)])}."
        )
        if desde == 0:
            r.motivo = (
                f"El artículo {cita.etiqueta} {de_ley} ya aparecía derogado en la versión "
                f"más antigua del archivo (DOF {dof(versiones[0])})."
            )
        return r
    if derogacion_dudosa(texto):
        r.comentar = True
        r.avisos.append(
            f"Una nota del propio texto dice que el artículo {cita.etiqueta} se derogó, pero el "
            "texto sigue ahí. Confírmalo en la fuente oficial antes de citarlo."
        )
    if (anual := EJERCICIO.search(ley["titulo"])) and anual[1] != f[:4]:
        r.motivo = f"Es la ley del ejercicio fiscal {anual[1]} y se consulta al {dof(f)}: " + (
            "todavía no rige." if anual[1] > f[:4] else "ese ejercicio ya terminó."
        )
        r.rotulo = "Es de otro ejercicio fiscal"
        r.comentar = True
        return r
    general = ley.get("vigencia") or {}
    if general.get("estado") == "invalida" and general.get("desde", "") <= f:
        r.estado = "invalido"
        r.motivo = (
            f"La Suprema Corte declaró inválida toda {la_ley}"
            + (
                f" (sentencia notificada el {dof(general['desde'])})"
                if general.get("desde")
                else ""
            )
            + ". El texto se conserva sólo como referencia."
        )
        return r
    if general.get("aviso"):
        r.avisos.append(general["aviso"])
    if (nota := invalidez(texto)) and (not nota[1] or nota[1] <= f):
        if nota[0] == "todo":
            r.estado = "invalido"
            r.motivo = (
                f"Según la nota del propio texto, la Suprema Corte declaró inválido el artículo "
                f"{cita.etiqueta} {de_ley} ({dof(nota[1])}). Revisa los efectos de la sentencia."
            )
            return r
        r.comentar = True
        if not notas:
            r.avisos.append(
                f"La Suprema Corte declaró inválida una parte del artículo {cita.etiqueta}, según "
                "una nota del propio texto. Revisa si es la que citas."
            )
    if invalidas := [t for _, desde, t in notas if desde <= f]:
        if any(clase == "invalidez_total" for clase, *_ in notas):
            r.estado = "invalido"
            r.motivo = invalidas[0]
            return r
        r.comentar = True
        r.avisos.extend(invalidas)
    unidad, falta = _unidad(texto, cita)
    if unidad is None and cita.inciso and not cita.apartado:
        # «artículo 123, inciso A), fracción IV»: así se cita a veces el apartado A.
        otra = replace(cita, apartado=cita.inciso.upper(), inciso=None)
        posible, _ = _unidad(texto, otra)
        if posible is not None:
            r.avisos.append(
                f"No hay inciso {cita.inciso}) en esa parte; se leyó como el apartado {otra.apartado}."
            )
            r.cita = cita = otra
            unidad = posible
    if unidad is None:
        r.estado = "no_existe"
        r.motivo = f"El artículo {cita.etiqueta} {de_ley} no tiene {falta} el {dof(f)}"
        if falta.startswith("fracción"):
            base = apartado(texto, cita.apartado) if cita.apartado else texto
            r.motivo += f" ({_rango_fracciones(base or texto)})"
        r.motivo += "."
        return r
    if (cita.fraccion or cita.inciso) and unidad_derogada(unidad):
        desde = vi
        while desde > 0:
            previo = _texto_en(art, desde - 1)
            u = _unidad(ley["textos"][previo], cita)[0] if previo is not None else None
            if u is None or not unidad_derogada(u):
                break
            desde -= 1
        r.estado = "derogado"
        genero = "derogado" if cita.inciso and not cita.fraccion else "derogada"
        r.motivo = (
            f"{_que(cita)[0].upper()}{_que(cita)[1:]} del artículo {cita.etiqueta} {de_ley} "
            f"está {genero} desde "
            f"{desde_cuando(desde, _unidad(ley['textos'][_texto_en(art, desde)], cita)[0])}."
        )
        if desde == 0:
            r.motivo = (
                f"{_que(cita)[0].upper()}{_que(cita)[1:]} del artículo {cita.etiqueta} {de_ley} "
                f"ya aparecía {genero} en la versión más antigua del archivo (DOF {dof(versiones[0])})."
            )
        return r
    base = quitar_notas(unidad)
    # Buscar el primer cambio posterior a la fecha.
    for desde, _hasta, tj in art["t"]:
        if desde <= vi:
            continue
        if tj == ti:
            continue
        nueva, _ = _unidad(ley["textos"][tj], cita)
        if nueva is None or unidad_derogada(nueva) or esta_derogado(ley["textos"][tj]):
            # En una fracción, sólo su propia nota: las demás son de otras partes del artículo.
            propia = nueva or ""
            if cita.fraccion or cita.inciso:
                propia = "\n".join([ln for ln in propia.splitlines() if ln.strip()][:2])
            real = derogado_dof(propia)
            version = ley["versiones"][desde]
            diferida = version.get("vigor", "") > f or any(
                d["dof"] == real and d["vigor"] > f for d in version.get("diferidos", [])
            )
            if real and versiones[vi] < real <= f and not diferida:
                # La versión del archivo es posterior, pero el decreto ya se había publicado.
                r.estado = "derogado"
                r.derogado_desde, r.derogado_version = real, versiones[desde]
                r.motivo = (
                    f"{_que(cita)[0].upper()}{_que(cita)[1:]} se derogó en el DOF {dof(real)}, antes "
                    f"del {dof(f)}. El archivo lo muestra a partir de la versión DOF {vdof(desde)}."
                )
                return r
            r.estado = "reformado"
            r.motivo = (
                f"Estaba en el texto del {dof(f)}, pero {_que(cita)} se derogó o dejó de aparecer en la "
                f"versión DOF {vdof(desde)}."
            )
            return r
        if quitar_notas(nueva) != base:
            r.estado = "reformado"
            r.motivo = f"Estaba en el texto del {dof(f)}, pero {_que(cita)} cambió en la versión DOF {vdof(desde)}."
            return r
    # ¿Desapareció después (hueco entre tramos)?
    ultimo_tramo = max(h for _, h, _ in art["t"])
    if ultimo_tramo < ultima:
        r.estado = "reformado"
        r.motivo = (
            f"Estaba en el texto del {dof(f)}, pero el artículo dejó de aparecer en la versión "
            f"DOF {vdof(ultimo_tramo + 1)}."
        )
        return r
    r.estado = "vigente"
    if vi == ultima:
        r.motivo = f"Está en la versión más reciente del archivo (DOF {dof(versiones[ultima])})."
    else:
        r.motivo = (
            f"Está en el texto del {dof(f)} (versión DOF {dof(versiones[vi])}) y no se registra cambio "
            f"hasta la versión más reciente (DOF {dof(versiones[ultima])})."
        )
    return r


def verificar_texto(
    texto: str,
    datos: Datos,
    fecha: date | str | None = None,
    *,
    ley_por_omision: str | None = None,
) -> list[Resultado]:
    from .extraer import extraer

    return [verificar(c, datos, fecha) for c in extraer(texto, ley_por_omision=ley_por_omision)]


__all__ = ["ESTADOS", "Datos", "Resultado", "romano_a_entero", "verificar", "verificar_texto"]
