from typing import Any, Dict, Optional

import requests

from config import API_BASE_URL, TIMEOUT


class ApiError(Exception):
    def __init__(self, message: str, status_code: Optional[int] = None) -> None:
        self.message = message
        self.status_code = status_code
        super().__init__(message)


class UnauthorizedError(ApiError):
    def __init__(self, message: Optional[str] = None) -> None:
        super().__init__(message or "No autorizado. Inicia sesión nuevamente.", 401)


class ForbiddenError(ApiError):
    def __init__(self, message: Optional[str] = None) -> None:
        super().__init__(message or "No tienes permiso para realizar esta acción.", 403)


class ValidationError(ApiError):
    def __init__(self, errors: Optional[Dict[str, Any]] = None) -> None:
        self.errors = errors or {}
        super().__init__("Los datos enviados no son válidos.", 422)


class NotFoundError(ApiError):
    def __init__(self) -> None:
        super().__init__("Recurso no encontrado.", 404)


class ConnectionFailedError(ApiError):
    def __init__(self) -> None:
        super().__init__("No se pudo conectar con el servidor.")


class ServerError(ApiError):
    def __init__(self, status_code: int = 500) -> None:
        super().__init__("Error interno del servidor.", status_code)


class TooManyRequestsError(ConnectionFailedError, ServerError):
    def __init__(self) -> None:
        ApiError.__init__(
            self,
            "Demasiadas solicitudes. Espera un momento e inténtalo de nuevo.",
            429,
        )


class ApiClient:
    def __init__(
        self,
        token: Optional[str] = None,
        base_url: Optional[str] = None,
        timeout: int = TIMEOUT,
    ) -> None:
        self.token = token
        self.base_url = (base_url or API_BASE_URL).rstrip("/")
        self.timeout = timeout

    def set_token(self, token: Optional[str]) -> None:
        self.token = token

    def _headers(self) -> Dict[str, str]:
        headers = {"Accept": "application/json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        url = f"{self.base_url}/{path.lstrip('/')}"
        headers = {**self._headers(), **kwargs.pop("headers", {})}
        kwargs.setdefault("timeout", self.timeout)
        params = kwargs.get("params")
        if isinstance(params, dict):
            kwargs["params"] = {
                clave: 1 if valor is True else 0 if valor is False else valor
                for clave, valor in params.items()
            }

        try:
            response = requests.request(method, url, headers=headers, **kwargs)
        except (requests.ConnectionError, requests.Timeout) as exc:
            raise ConnectionFailedError() from exc

        if 200 <= response.status_code < 300:
            if response.status_code == 204 or not response.content:
                return None
            try:
                return response.json()
            except ValueError:
                return None

        try:
            payload = response.json()
        except ValueError:
            payload = {}

        status = response.status_code
        server_message = None
        if isinstance(payload, dict) and payload.get("message"):
            server_message = str(payload["message"])

        if status == 401:
            raise UnauthorizedError(server_message)
        if status == 403:
            raise ForbiddenError(server_message)
        if status == 422:
            errors = payload.get("errors") if isinstance(payload, dict) else {}
            raise ValidationError(errors if isinstance(errors, dict) else {})
        if status == 404:
            raise NotFoundError()
        if status == 429:
            raise TooManyRequestsError()
        if status >= 500:
            raise ServerError(status)

        raise ApiError(server_message or "Ocurrió un error inesperado.", status)

    def get(self, path: str, **kwargs: Any) -> Any:
        return self._request("GET", path, **kwargs)

    def post(self, path: str, **kwargs: Any) -> Any:
        return self._request("POST", path, **kwargs)

    def put(self, path: str, **kwargs: Any) -> Any:
        return self._request("PUT", path, **kwargs)

    def patch(self, path: str, **kwargs: Any) -> Any:
        return self._request("PATCH", path, **kwargs)

    def delete(self, path: str, **kwargs: Any) -> Any:
        return self._request("DELETE", path, **kwargs)


api_client = ApiClient()
