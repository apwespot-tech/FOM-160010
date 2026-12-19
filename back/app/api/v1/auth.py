from typing import Literal

from fastapi import APIRouter, Cookie, Response, status
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession
from app.core.config import get_settings
from app.core.exceptions import AppError, conflict
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.models import User
from app.schemas.auth import AuthResponse, LoginRequest, RegisterRequest, UserOut
from app.schemas.common import MessageOut

router = APIRouter(prefix="/auth", tags=["auth"])
settings = get_settings()


def _set_refresh_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=settings.cookie_name,
        value=token,
        max_age=settings.refresh_token_expire_days * 24 * 60 * 60,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,  # type: ignore[arg-type]
        path="/api/v1/auth",
    )


def _clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(
        key=settings.cookie_name,
        path="/api/v1/auth",
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,  # type: ignore[arg-type]
    )


def _auth_response(user: User) -> AuthResponse:
    return AuthResponse(
        access_token=create_access_token(user.id),
        user=UserOut.model_validate(user),
    )


@router.post(
    "/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED
)
async def register(
    payload: RegisterRequest, response: Response, session: DbSession
) -> AuthResponse:
    existing = (
        await session.execute(select(User.id).where(User.email == payload.email))
    ).scalar_one_or_none()
    if existing is not None:
        raise conflict(
            "email_taken", "Пользователь с таким email уже зарегистрирован"
        )
    user = User(
        email=payload.email,
        display_name=payload.display_name,
        password_hash=hash_password(payload.password),
    )
    session.add(user)
    await session.commit()
    await session.refresh(user)
    _set_refresh_cookie(response, create_refresh_token(user.id))
    return _auth_response(user)


@router.post("/login", response_model=AuthResponse)
async def login(
    payload: LoginRequest, response: Response, session: DbSession
) -> AuthResponse:
    user = (
        await session.execute(select(User).where(User.email == payload.email))
    ).scalar_one_or_none()
    if user is None or not verify_password(payload.password, user.password_hash):
        raise AppError(
            status.HTTP_401_UNAUTHORIZED,
            "invalid_credentials",
            "Неверный email или пароль",
        )
    _set_refresh_cookie(response, create_refresh_token(user.id))
    return _auth_response(user)


@router.post("/refresh", response_model=AuthResponse)
async def refresh(
    response: Response,
    session: DbSession,
    refresh_token: str | None = Cookie(default=None, alias=settings.cookie_name),
) -> AuthResponse:
    if not refresh_token:
        raise AppError(
            status.HTTP_401_UNAUTHORIZED, "refresh_invalid", "Сессия истекла"
        )
    user_id = decode_token(refresh_token, "refresh")
    user = None
    if user_id is not None:
        user = (
            await session.execute(select(User).where(User.id == user_id))
        ).scalar_one_or_none()
    if user is None:
        _clear_refresh_cookie(response)
        raise AppError(
            status.HTTP_401_UNAUTHORIZED, "refresh_invalid", "Сессия истекла"
        )
    _set_refresh_cookie(response, create_refresh_token(user.id))
    return _auth_response(user)


@router.post("/logout", response_model=MessageOut)
async def logout(response: Response) -> MessageOut:
    _clear_refresh_cookie(response)
    return MessageOut(message="Вы вышли из аккаунта")


@router.get("/me", response_model=UserOut)
async def me(current_user: CurrentUser) -> UserOut:
    return UserOut.model_validate(current_user)
