from fastapi import APIRouter, Request, Response

from app.config import get_settings
from app.deps import (
    ACCESS_COOKIE,
    CSRF_COOKIE,
    REFRESH_COOKIE,
    SESSION_COOKIE,
    CurrentUser,
    DbSession,
    check_csrf,
    check_origin,
    client_ip,
)
from app.schemas import AuthOut, LoginIn, RegisterIn, UserOut
from app.services import auth as svc

router = APIRouter(prefix="/auth", tags=["auth"])


def _set_cookies(response: Response, access: str, refresh: str, expires_in: int) -> None:
    s = get_settings()
    common = {"secure": s.cookie_secure, "samesite": "lax"}
    refresh_age = s.refresh_token_days * 86400
    response.set_cookie(ACCESS_COOKIE, access, max_age=expires_in, httponly=True, path="/", **common)  # type: ignore[arg-type]
    response.set_cookie(REFRESH_COOKIE, refresh, max_age=refresh_age, httponly=True, path="/api/v1/auth", **common)  # type: ignore[arg-type]
    response.set_cookie(SESSION_COOKIE, "1", max_age=refresh_age, httponly=False, path="/", **common)  # type: ignore[arg-type]
    response.set_cookie(CSRF_COOKIE, svc.new_csrf_token(), max_age=refresh_age, httponly=False, path="/", **common)  # type: ignore[arg-type]


def _clear_cookies(response: Response) -> None:
    for name, path in [
        (ACCESS_COOKIE, "/"),
        (REFRESH_COOKIE, "/api/v1/auth"),
        (SESSION_COOKIE, "/"),
        (CSRF_COOKIE, "/"),
    ]:
        response.delete_cookie(name, path=path)


@router.post("/register", response_model=UserOut, status_code=201)
def register(body: RegisterIn, request: Request, db: DbSession) -> object:
    """First-user bootstrap. Returns 404 once any user exists."""
    check_origin(request)
    return svc.register_first_user(db, body.email, body.password)


@router.post("/login", response_model=AuthOut)
def login(body: LoginIn, request: Request, response: Response, db: DbSession) -> AuthOut:
    check_origin(request)
    user = svc.authenticate(db, body.email, body.password, client_ip(request))
    access, refresh, expires_in = svc.issue_session(db, user, request.headers.get("user-agent"))
    _set_cookies(response, access, refresh, expires_in)
    return AuthOut(user=UserOut.model_validate(user), expires_in=expires_in)


@router.post("/refresh", response_model=AuthOut)
def refresh(request: Request, response: Response, db: DbSession) -> AuthOut:
    check_csrf(request)
    user, access, new_refresh, expires_in = svc.rotate_refresh(
        db, request.cookies.get(REFRESH_COOKIE), request.headers.get("user-agent")
    )
    _set_cookies(response, access, new_refresh, expires_in)
    return AuthOut(user=UserOut.model_validate(user), expires_in=expires_in)


@router.post("/logout", status_code=204)
def logout(request: Request, db: DbSession) -> Response:
    check_csrf(request)
    svc.revoke_session(db, request.cookies.get(REFRESH_COOKIE))
    response = Response(status_code=204)
    _clear_cookies(response)
    return response


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser) -> object:
    return user
