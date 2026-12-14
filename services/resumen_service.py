from typing import Any, Dict

from models import Resumen
from services.api_client import api_client


def _objeto(payload: Any) -> Dict[str, Any]:
    if isinstance(payload, dict):
        data = payload.get("data")
        if isinstance(data, dict):
            return data
        return payload
    return {}


def obtener() -> Resumen:
    return Resumen.from_dict(_objeto(api_client.get("/resumen")))
