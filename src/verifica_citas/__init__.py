"""verifica-citas: linter de citas legales mexicanas contra el historial de leyes-mx."""

from .extraer import Cita, extraer
from .verificar import ESTADOS, Datos, Resultado, verificar, verificar_texto

__version__ = "0.1.0"

__all__ = [
    "ESTADOS",
    "Cita",
    "Datos",
    "Resultado",
    "__version__",
    "extraer",
    "verificar",
    "verificar_texto",
]
