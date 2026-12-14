from typing import Any, Dict, List, Tuple

from models import Categoria
from services.api_client import api_client


def _objeto(payload: Any) -> Dict[str, Any]:
    if isinstance(payload, dict):
        data = payload.get("data")
        if isinstance(data, dict):
            return data
        return payload
    return {}


def _pagina(payload: Any) -> Tuple[List[Dict[str, Any]], int]:
    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)], 1
    if not isinstance(payload, dict):
        return [], 1
    elementos = payload.get("data")
    if isinstance(elementos, dict):
        meta = elementos.get("meta")
        ultima = 1
        if isinstance(meta, dict) and isinstance(meta.get("last_page"), int):
            ultima = max(1, meta["last_page"])
        lista = elementos.get("data")
        if isinstance(lista, list):
            return [item for item in lista if isinstance(item, dict)], ultima
        return [], 1
    if not isinstance(elementos, list):
        return [], 1
    meta = payload.get("meta")
    ultima = 1
    if isinstance(meta, dict) and isinstance(meta.get("last_page"), int):
        ultima = max(1, meta["last_page"])
    return [item for item in elementos if isinstance(item, dict)], ultima


def listar() -> List[Categoria]:
    categorias: List[Categoria] = []
    pagina = 1
    while True:
        payload = api_client.get("/categorias", params={"page": pagina})
        elementos, ultima = _pagina(payload)
        categorias.extend(Categoria.from_dict(item) for item in elementos)
        if pagina >= ultima:
            break
        pagina += 1
    return categorias


def crear(datos: Dict[str, Any]) -> Categoria:
    payload = api_client.post("/categorias", json=datos)
    return Categoria.from_dict(_objeto(payload))


def actualizar(id: int, datos: Dict[str, Any]) -> Categoria:
    payload = api_client.patch(f"/categorias/{id}", json=datos)
    return Categoria.from_dict(_objeto(payload))


def eliminar(id: int) -> None:
    api_client.delete(f"/categorias/{id}")
