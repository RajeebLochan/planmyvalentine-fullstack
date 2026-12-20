from __future__ import annotations

from rest_framework import status
from rest_framework.exceptions import ErrorDetail
from rest_framework.response import Response
from rest_framework.views import exception_handler


def _message(data) -> str:
    if isinstance(data, dict):
        detail = data.get("detail")
        if detail:
            return str(detail)
        for value in data.values():
            message = _message(value)
            if message:
                return message
    if isinstance(data, list) and data:
        return _message(data[0])
    if isinstance(data, (str, ErrorDetail)):
        return str(data)
    return "The request could not be completed."


def _code(data, fallback: str) -> str:
    if isinstance(data, ErrorDetail):
        return data.code
    if isinstance(data, dict):
        detail = data.get("detail")
        if isinstance(detail, ErrorDetail):
            return detail.code
    return fallback


def api_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is None:
        return None
    fallback = {
        status.HTTP_400_BAD_REQUEST: "validation_error",
        status.HTTP_401_UNAUTHORIZED: "authentication_required",
        status.HTTP_403_FORBIDDEN: "permission_denied",
        status.HTTP_404_NOT_FOUND: "not_found",
        status.HTTP_429_TOO_MANY_REQUESTS: "rate_limited",
    }.get(response.status_code, "request_failed")
    original = response.data
    response.data = {
        "error": {
            "code": _code(original, fallback),
            "message": _message(original),
            "details": original,
        }
    }
    return response


def error_response(message: str, code: str, http_status: int) -> Response:
    return Response(
        {"error": {"code": code, "message": message, "details": {}}},
        status=http_status,
    )
