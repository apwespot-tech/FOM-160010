from datetime import UTC, datetime, timedelta
from secrets import token_urlsafe

from fastapi import APIRouter, HTTPException, Response, status
from pwdlib import PasswordHash
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .dependencies import CurrentSession, CurrentUser, Db
from .models import AuthSession, User
from .schemas import AuthRead, CredentialsInput, HouseholdInput, UserRead
from .seed import seed_catalog
from .tokens import token_digest

router = APIRouter(prefix="/auth", tags=["auth"])
_PASSWORDS = PasswordHash.recommended()
_DUMMY_PASSWORD_HASH = _PASSWORDS.hash(token_urlsafe(32))
_SESSION_LIFETIME = timedelta(days=14)


def issue_session(db: Session, user: User) -> AuthRead:
    token = token_urlsafe(32)
    now = datetime.now(UTC)
    db.execute(
        delete(AuthSession).where(
            AuthSession.user_id == user.id, AuthSession.expires_at <= now
        )
    )
    db.add(
        AuthSession(
            token_digest=token_digest(token),
            user_id=user.id,
            expires_at=now + _SESSION_LIFETIME,
        )
    )
    db.commit()
    return AuthRead(token=token, user=UserRead.model_validate(user))


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(payload: CredentialsInput, db: Db) -> AuthRead:
    user = User(
        email=payload.email.lower(),
        password_hash=_PASSWORDS.hash(payload.password.get_secret_value()),
    )
    db.add(user)
    try:
        db.flush()
    except IntegrityError as error:
        db.rollback()
        if (
            getattr(getattr(error.orig, "diag", None), "constraint_name", None)
            == "uq_users_email"
        ):
            raise HTTPException(
                status.HTTP_409_CONFLICT, "Этот адрес уже зарегистрирован"
            ) from error
        raise

    seed_catalog(db, user.id)
    return issue_session(db, user)


@router.post("/login")
def login(payload: CredentialsInput, db: Db) -> AuthRead:
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    digest = user.password_hash if user is not None else _DUMMY_PASSWORD_HASH
    verified = _PASSWORDS.verify(payload.password.get_secret_value(), digest)
    if user is None or not verified:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Неверная почта или пароль",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return issue_session(db, user)


@router.get("/me")
def current_user(user: CurrentUser) -> UserRead:
    return UserRead.model_validate(user)


@router.put("/household")
def update_household(payload: HouseholdInput, user: CurrentUser, db: Db) -> UserRead:
    user.household_size = payload.household_size
    db.commit()
    return UserRead.model_validate(user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(auth_session: CurrentSession, db: Db) -> Response:
    db.execute(
        delete(AuthSession).where(AuthSession.token_digest == auth_session.token_digest)
    )
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
