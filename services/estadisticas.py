from datetime import date, datetime, timedelta
from typing import List, Optional, Sequence, Tuple

from models import SesionEnfoque

_DIAS = ("L", "M", "X", "J", "V", "S", "D")


def fecha_desde_iso(valor: object) -> Optional[date]:
    if isinstance(valor, datetime):
        momento = valor.astimezone() if valor.tzinfo is not None else valor
        return momento.date()
    if isinstance(valor, date):
        return valor
    if isinstance(valor, str):
        texto = valor.strip()
        if not texto:
            return None
        if "T" in texto or " " in texto:
            normalizado = f"{texto[:-1]}+00:00" if texto.upper().endswith("Z") else texto
            try:
                momento = datetime.fromisoformat(normalizado)
            except ValueError:
                momento = None
            if momento is not None:
                if momento.tzinfo is not None:
                    momento = momento.astimezone()
                return momento.date()
        try:
            return date.fromisoformat(texto[:10])
        except ValueError:
            return None
    return None


def inicio_semana(referencia: Optional[date] = None) -> date:
    base = referencia or date.today()
    if isinstance(base, datetime):
        base = base.date()
    return base - timedelta(days=base.weekday())


def rango_desde_semanas(semanas: int, referencia: Optional[date] = None) -> date:
    total = max(1, int(semanas))
    return inicio_semana(referencia) - timedelta(weeks=total - 1)


def minutos_por_semana(
    sesiones: Sequence[SesionEnfoque],
    semanas: int = 6,
    referencia: Optional[date] = None,
) -> List[Tuple[date, int]]:
    total_semanas = max(1, int(semanas))
    actual = inicio_semana(referencia)
    inicios = [
        actual - timedelta(weeks=total_semanas - 1 - indice)
        for indice in range(total_semanas)
    ]
    minutos = {inicio: 0 for inicio in inicios}
    for sesion in sesiones:
        if not getattr(sesion, "completed", False):
            continue
        fecha = fecha_desde_iso(getattr(sesion, "started_at", None))
        if fecha is None:
            continue
        inicio = fecha - timedelta(days=fecha.weekday())
        if inicio in minutos:
            minutos[inicio] += int(getattr(sesion, "minutes", 0) or 0)
    return [(inicio, minutos[inicio]) for inicio in inicios]


def etiqueta_dia(fecha: date) -> str:
    return _DIAS[fecha.weekday()]


def etiqueta_fecha_corta(fecha: date) -> str:
    return f"{fecha.day:02d}/{fecha.month:02d}"
