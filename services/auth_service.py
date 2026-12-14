from typing import Optional, Tuple

from models import Usuario
from services.api_client import api_client

DEVICE_NAME = "flet-movil"


def set_token(token: Optional[str]) -> None:
    api_client.set_token(token)


def login(email: str, password: str) -> Tuple[str, Usuario]:
    payload = api_client.post(
        "/login",
        json={
            "email": email,
            "password": password,
            "device_name": DEVICE_NAME,
        },
    )
    data = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(data, dict):
        data = {}
    token = data.get("token") or ""
    usuario = Usuario.from_dict(data.get("user"))
    return token, usuario


def logout() -> None:
    api_client.post("/logout")


def me() -> Usuario:
    payload = api_client.get("/me")
    data = payload.get("data") if isinstance(payload, dict) else None
    return Usuario.from_dict(data if isinstance(data, dict) else payload)
