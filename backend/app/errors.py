from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class CloudOpsError(Exception):
    """Base domain error mapped to the unified API error contract."""

    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


class ValidationError(CloudOpsError):
    def __init__(self, message: str) -> None:
        super().__init__(400, "VALIDATION_ERROR", message)


class UnauthorizedError(CloudOpsError):
    def __init__(self, message: str = "Authentication required") -> None:
        super().__init__(401, "UNAUTHORIZED", message)


class ForbiddenError(CloudOpsError):
    def __init__(self, message: str = "Operation not permitted") -> None:
        super().__init__(403, "FORBIDDEN", message)


class NotFoundError(CloudOpsError):
    def __init__(self, message: str = "Resource not found") -> None:
        super().__init__(404, "NOT_FOUND", message)


class ConflictError(CloudOpsError):
    def __init__(self, message: str) -> None:
        super().__init__(409, "CONFLICT", message)


class UpstreamUnavailableError(CloudOpsError):
    def __init__(self, message: str = "Upstream service unavailable") -> None:
        super().__init__(503, "UPSTREAM_UNAVAILABLE", message)


def build_error_response(
    status_code: int, code: str, message: str, request_id: str
) -> JSONResponse:
    """Return a sanitized error JSON response with request_id."""
    return JSONResponse(
        status_code=status_code,
        content={
            "error": {
                "code": code,
                "message": message,
                "request_id": request_id,
            }
        },
        headers={"X-Request-ID": request_id},
    )


async def cloudops_error_handler(request: Request, exc: CloudOpsError) -> JSONResponse:
    request_id = getattr(request.state, "request_id", "unknown")
    return build_error_response(exc.status_code, exc.code, exc.message, request_id)


async def validation_error_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    request_id = getattr(request.state, "request_id", "unknown")
    first_err = exc.errors()[0] if exc.errors() else {}
    loc = ".".join(str(part) for part in first_err.get("loc", []))
    msg = first_err.get("msg", "Invalid request parameters")
    detail = f"{loc}: {msg}" if loc else msg
    return build_error_response(422, "VALIDATION_ERROR", detail, request_id)


async def unhandled_error_handler(request: Request, _exc: Exception) -> JSONResponse:
    request_id = getattr(request.state, "request_id", "unknown")
    return build_error_response(
        500, "INTERNAL_ERROR", "An internal server error occurred", request_id
    )
