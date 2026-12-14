from typing import Any, Dict, List, Optional, Tuple

from models import Tarea
from services.api_client import api_client

_FILTROS = ("estado", "categoria_id", "q", "desde", "hasta", "orden", "direccion")


def _objeto(payload: Any) -> Dict[str, Any]:
    if isinstance(payload, dict):
        data = payload.get("data")
        if isinstance(data, dict):
            return data
        return payload
    return {}


def _elementos(payload: Any) -> List[Dict[str, Any]]:
    data = payload.get("data") if isinstance(payload, dict) else payload
    if not isinstance(data, list):
        return []
    return [item for item in data if isinstance(item, dict)]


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


def _parametros(filtros: Optional[Dict[str, Any]], pagina: int, por_pagina: int) -> Dict[str, Any]:
    params: Dict[str, Any] = {}
    datos = filtros or {}
    for clave in _FILTROS:
        valor = datos.get(clave)
        if valor is None:
            continue
        if isinstance(valor, str):
            valor = valor.strip()
            if not valor:
                continue
        params[clave] = valor
    params["page"] = pagina
    params["per_page"] = por_pagina
    return params


def listar(
    filtros: Optional[Dict[str, Any]] = None,
    pagina: int = 1,
    por_pagina: int = 15,
) -> Tuple[List[Tarea], Dict[str, int]]:
    payload = api_client.get(
        "/tareas", params=_parametros(filtros, pagina, por_pagina)
    )
    return [Tarea.from_dict(item) for item in _elementos(payload)], _meta(payload)


def obtener(id: int) -> Tarea:
    return Tarea.from_dict(_objeto(api_client.get(f"/tareas/{id}")))


def crear(datos: Dict[str, Any]) -> Tarea:
    return Tarea.from_dict(_objeto(api_client.post("/tareas", json=datos)))


def actualizar(id: int, datos: Dict[str, Any]) -> Tarea:
    return Tarea.from_dict(_objeto(api_client.put(f"/tareas/{id}", json=datos)))


def eliminar(id: int) -> None:
    api_client.delete(f"/tareas/{id}")


def completar(id: int) -> Tarea:
    return Tarea.from_dict(_objeto(api_client.patch(f"/tareas/{id}/completar")))
