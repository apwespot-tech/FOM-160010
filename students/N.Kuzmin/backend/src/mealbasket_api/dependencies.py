from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from .models import AuthSession, User
from .tokens import token_digest


def database_session(request: Request) -> Iterator[Session]:
    with request.app.state.session_factory() as session:
        yield session


Db = Annotated[Session, Depends(database_session)]
bearer = HTTPBearer(auto_error=False)


def authentication_required() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Войдите в аккаунт",
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_auth_session(
    db: Db, credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]
) -> AuthSession:
    if credentials is None or len(credentials.credentials) != 43:
        raise authentication_required()

    auth_session = db.scalar(
        select(AuthSession)
        .options(joinedload(AuthSession.user))
        .where(
            AuthSession.token_digest == token_digest(credentials.credentials),
            AuthSession.expires_at > func.now(),
        )
    )
    if auth_session is None:
        raise authentication_required()
    return auth_session


CurrentSession = Annotated[AuthSession, Depends(get_auth_session)]


def get_current_user(auth_session: CurrentSession) -> User:
    return auth_session.user


CurrentUser = Annotated[User, Depends(get_current_user)]
