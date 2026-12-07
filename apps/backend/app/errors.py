"""One error type for expected failures, rendered as RFC 9457 problem+json."""

from typing import Any


class AppError(Exception):
    status_code = 400
    code = "bad_request"

    def __init__(
        self,
        detail: str,
        *,
        code: str | None = None,
        status_code: int | None = None,
        headers: dict[str, str] | None = None,
        extra: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(detail)
        self.detail = detail
        if code:
            self.code = code
        if status_code:
            self.status_code = status_code
        self.headers = headers or {}
        self.extra = extra or {}


class NotFound(AppError):
    status_code, code = 404, "not_found"


class Conflict(AppError):
    status_code, code = 409, "conflict"


class Unauthorized(AppError):
    status_code, code = 401, "unauthorized"


class Forbidden(AppError):
    status_code, code = 403, "forbidden"


class ValidationFailed(AppError):
    status_code, code = 422, "validation_error"


class Locked(AppError):
    status_code, code = 423, "locked"


class TooManyRequests(AppError):
    status_code, code = 429, "rate_limited"


class NotImplementedYet(AppError):
    status_code, code = 501, "not_implemented"


class Unavailable(AppError):
    status_code, code = 503, "unavailable"
