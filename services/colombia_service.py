from typing import Any, Dict, List, Optional, Tuple

from models import Ciudad, Departamento
from services.api_client import api_client


def _elementos(payload: Any) -> List[Dict[str, Any]]:
    data = payload.get("data") if isinstance(payload, dict) else payload
    if not isinstance(data, list):
        return []
    return [item for item in data if isinstance(item, dict)]


def _objeto(payload: Any) -> Dict[str, Any]:
    data = payload.get("data") if isinstance(payload, dict) else None
    if isinstance(data, dict):
        return data
    return payload if isinstance(payload, dict) else {}


def _meta(payload: Any) -> Dict[str, int]:
    meta = payload.get("meta") if isinstance(payload, dict) else None
    if not isinstance(meta, dict):
        meta = {}
    return {
        "current_page": int(meta.get("current_page") or 1),
        "last_page": max(1, int(meta.get("last_page") or 1)),
        "total": int(meta.get("total") or 0),
        "per_page": int(meta.get("per_page") or 0),
    }


def _parametros(
    pagina: int, por_pagina: int, q: Optional[str]
) -> Dict[str, Any]:
    params: Dict[str, Any] = {
        "page": max(1, int(pagina)),
        "per_page": max(1, min(50, int(por_pagina))),
    }
    texto = (q or "").strip()
    if texto:
        params["q"] = texto
    return params


def listar_departamentos(
    pagina: int = 1,
    por_pagina: int = 50,
    q: Optional[str] = None,
) -> Tuple[List[Departamento], Dict[str, int]]:
    payload = api_client.get(
        "/colombia/departamentos",
        params=_parametros(pagina, por_pagina, q),
    )
    return [
        Departamento.from_dict(item) for item in _elementos(payload)
    ], _meta(payload)


def obtener_departamento(departamento_id: int) -> Departamento:
    payload = api_client.get(
        f"/colombia/departamentos/{int(departamento_id)}"
    )
    return Departamento.from_dict(_objeto(payload))


def listar_ciudades(
    departamento_id: int,
    pagina: int = 1,
    por_pagina: int = 20,
    q: Optional[str] = None,
) -> Tuple[List[Ciudad], Dict[str, int]]:
    payload = api_client.get(
        f"/colombia/departamentos/{int(departamento_id)}/ciudades",
        params=_parametros(pagina, por_pagina, q),
    )
    return [Ciudad.from_dict(item) for item in _elementos(payload)], _meta(
        payload
    )
