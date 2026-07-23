"""Middlewares HTTP para la API propia de KalshiGuard (sección 41).

A diferencia de `readonly_http_client.py` (que protege las llamadas
*salientes* a Kalshi/Binance), este módulo protege las solicitudes
*entrantes* a la propia API: encabezados de seguridad en cada respuesta y un
límite de tamaño de solicitud. Toda la API es `GET` (ver `app/api/*`), así que
no se espera ningún cuerpo de solicitud legítimo — un límite bajo es
suficiente y no restringe ningún uso real.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.status import HTTP_413_CONTENT_TOO_LARGE

_MAX_REQUEST_BODY_BYTES = 16 * 1024

_SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": "default-src 'none'",
    "Cross-Origin-Resource-Policy": "same-origin",
}


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        response = await call_next(request)
        for name, value in _SECURITY_HEADERS.items():
            response.headers.setdefault(name, value)
        return response


class RequestSizeLimitMiddleware(BaseHTTPMiddleware):
    """Rechaza cualquier solicitud cuyo `Content-Length` declarado supere
    `_MAX_REQUEST_BODY_BYTES`. Toda la API es de solo lectura (`GET`) y no
    espera cuerpo alguno; este límite es una defensa adicional, no una
    restricción sobre un uso real."""

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        content_length = request.headers.get("content-length")
        if content_length is not None:
            try:
                declared_size = int(content_length)
            except ValueError:
                declared_size = _MAX_REQUEST_BODY_BYTES + 1
            if declared_size > _MAX_REQUEST_BODY_BYTES:
                return Response(status_code=HTTP_413_CONTENT_TOO_LARGE)
        return await call_next(request)
