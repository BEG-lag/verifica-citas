"""Dónde vive el índice: caché local, descarga del sitio o construcción desde leyes-mx."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from datetime import date
from pathlib import Path

from .verificar import Datos, hoy_mx

URL_DATOS = "https://beg-lag.github.io/verifica-citas/data"
DIAS_INDICE = 8
URL_LEYES_MX = "https://github.com/BEG-lag/leyes-mx.git"


def directorio_por_omision() -> Path:
    if env := os.environ.get("VERIFICA_CITAS_DATOS"):
        return Path(env).expanduser()
    base = os.environ.get("XDG_CACHE_HOME") or (Path.home() / ".cache")
    return Path(base) / "verifica-citas"


def _bajar(url: str, destino: Path) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    peticion = urllib.request.Request(url, headers={"User-Agent": "verifica-citas"})
    with (
        urllib.request.urlopen(peticion, timeout=60) as r,
        tempfile.NamedTemporaryFile("wb", delete=False, dir=destino.parent) as tmp,
    ):
        shutil.copyfileobj(r, tmp)
    Path(tmp.name).replace(destino)


class DatosRemotos(Datos):
    """Índice en caché local que baja del sitio cada ley la primera vez que se cita."""

    def __init__(self, directorio: Path, url: str = URL_DATOS, *, avisar: bool = True) -> None:
        self.url = url.rstrip("/")
        if not (directorio / "catalogo.json").exists():
            if avisar:
                print(f"Descargando el catálogo de {self.url} ...", file=sys.stderr)
            _bajar(f"{self.url}/catalogo.json", directorio / "catalogo.json")
        super().__init__(directorio)
        self.avisar = avisar
        self._refrescar()

    def _refrescar(self) -> None:
        """Un índice viejo daría por vigente lo que ya cambió: cada semana se vuelve a bajar."""
        try:
            edad = (hoy_mx() - date.fromisoformat(self.catalogo["generado"])).days
        except (KeyError, ValueError):
            edad = DIAS_INDICE + 1
        if edad <= DIAS_INDICE:
            return
        nuevo = self.directorio / "catalogo.nuevo.json"
        try:
            _bajar(f"{self.url}/catalogo.json", nuevo)
        except OSError:
            print(
                f"AVISO: el índice tiene {edad} días y no se pudo actualizar. Puede no reflejar "
                "reformas recientes.",
                file=sys.stderr,
            )
            return
        if json.loads(nuevo.read_text("utf-8")) == self.catalogo:
            nuevo.unlink()
            return
        # Las leyes se vuelven a bajar conforme se citan.
        shutil.rmtree(self.directorio / "leyes", ignore_errors=True)
        nuevo.replace(self.directorio / "catalogo.json")
        super().__init__(self.directorio)

    def ley(self, slug: str) -> dict:
        ruta = self.directorio / "leyes" / f"{slug}.json"
        if not ruta.exists():
            if self.avisar:
                print(f"Descargando {slug}.json ...", file=sys.stderr)
            _bajar(f"{self.url}/leyes/{slug}.json", ruta)
        return super().ley(slug)


def abrir(directorio: Path | str | None = None, *, descargar: bool = True) -> Datos:
    d = Path(directorio) if directorio else directorio_por_omision()
    if (d / "catalogo.json").exists() and not descargar:
        return Datos(d)
    if descargar:
        return DatosRemotos(d)
    return Datos(d)


def descargar_todo(directorio: Path, url: str = URL_DATOS) -> dict:
    tmp = directorio.with_name(directorio.name + ".nuevo")
    shutil.rmtree(tmp, ignore_errors=True)
    _bajar(f"{url}/catalogo.json", tmp / "catalogo.json")
    catalogo = json.loads((tmp / "catalogo.json").read_text("utf-8"))
    for ley in catalogo["leyes"]:
        _bajar(f"{url}/leyes/{ley['slug']}.json", tmp / "leyes" / f"{ley['slug']}.json")
    shutil.rmtree(directorio, ignore_errors=True)
    tmp.replace(directorio)
    return catalogo


def construir_desde(fuente: str, directorio: Path, estatales: str | None = None) -> dict:
    """Construye el índice desde una copia local de leyes-mx o desde una URL de git."""
    from .indice import construir

    locales = Path(estatales).expanduser() if estatales else None
    ruta = Path(fuente).expanduser()
    if ruta.exists():
        return construir(ruta, directorio, estatales=locales)
    with tempfile.TemporaryDirectory() as tmp:
        clon = Path(tmp) / "leyes-mx.git"
        subprocess.run(
            ["git", "clone", "--bare", "--quiet", fuente, str(clon)],
            check=True,
        )
        return construir(clon, directorio, estatales=locales)
