"""verifica-citas: linter de citas legales mexicanas contra el historial de leyes-mx."""

from .extraer import Cita, extraer
from .tesis import ESTADOS_TESIS, CitaTesis, extraer_tesis
from .verificar import ESTADOS, Datos, Resultado, verificar, verificar_texto

__version__ = "0.1.0"

__all__ = [
    "ESTADOS",
    "ESTADOS_TESIS",
    "Cita",
    "CitaTesis",
    "Datos",
    "Resultado",
    "__version__",
    "extraer",
    "extraer_tesis",
    "verificar",
    "verificar_texto",
]
