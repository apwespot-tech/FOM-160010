import secrets
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Event, Movie, User, WheelSpin
from app.schemas import WheelMovie, WheelSettings, WheelSpinOut, WheelState

LEAD_SECONDS = 3  # запас, чтобы все браузеры успели узнать о старте
LATE_GRACE_SECONDS = 3


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def aware(value: datetime | None) -> datetime | None:
    return value.replace(tzinfo=timezone.utc) if value else None

def to_naive_utc(value: datetime) -> datetime:
    if value.tzinfo is not None:
        return value.astimezone(timezone.utc).replace(tzinfo=None)
    return value

def spin_end(spin: WheelSpin) -> datetime:
    return spin.started_at + timedelta(milliseconds=spin.duration_ms)


def get_movies(db: Session, event_id: int) -> list[Movie]:
    return list(
        db.scalars(
            select(Movie).where(Movie.event_id == event_id).order_by(Movie.id)
        ).all()
    )


def get_spins(db: Session, event_id: int) -> list[WheelSpin]:
    return list(
        db.scalars(
            select(WheelSpin)
            .where(WheelSpin.event_id == event_id)
            .order_by(WheelSpin.round_no)
        ).all()
    )


def eliminated_ids(event: Event, spins: list[WheelSpin], now: datetime) -> set[int]:
    if event.wheel_mode != "elimination":
        return set()
    return {s.movie_id for s in spins if spin_end(s) <= now}


def is_locked(event: Event, spins: list[WheelSpin], now: datetime) -> bool:
    if spins:
        return True
    if event.spin_at is None:
        return False
    if event.start_mode == "manual":
        return True
    return event.spin_at <= now


def create_spin(
    db: Session,
    event: Event,
    started_at: datetime,
    active: list[Movie],
    round_no: int,
) -> bool:
    sectors = [m.id for m in active]
    winner = sectors[secrets.randbelow(len(sectors))]
    spin = WheelSpin(
        event_id=event.id,
        round_no=round_no,
        movie_id=winner,
        sectors=sectors,
        started_at=started_at,
        duration_ms=event.spin_seconds * 1000,
        turns=min(3 + event.spin_seconds // 4, 20),
        sector_offset=0.15 + secrets.randbelow(71) / 100,
    )
    db.add(spin)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        return False
    return True


def ensure_due_spin(db: Session, event: Event) -> None:
    """Если назначенное время пришло, а вращения ещё нет, создаём его."""
    if event.kind != "wheel" or event.spin_at is None:
        return
    now = utcnow()
    if event.spin_at > now:
        return
    if get_spins(db, event.id):
        return
    movies = get_movies(db, event.id)
    if len(movies) < 2:
        return
    late = now - event.spin_at > timedelta(seconds=LATE_GRACE_SECONDS)
    started_at = now + timedelta(seconds=LEAD_SECONDS) if late else event.spin_at
    create_spin(db, event, started_at, movies, 1)


def ensure_editable(db: Session, event: Event) -> None:
    if event.kind != "wheel":
        return
    ensure_due_spin(db, event)
    if is_locked(event, get_spins(db, event.id), utcnow()):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            "Колесо уже запущено, список фильмов изменить нельзя",
        )


def check_movie_limit(db: Session, event: Event, user: User) -> None:
    if event.kind != "wheel" or user.id == event.owner_id:
        return
    count = db.scalar(
        select(func.count())
        .select_from(Movie)
        .where(Movie.event_id == event.id, Movie.added_by == user.id)
    )
    if count >= event.movie_limit:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f"Лимит фильмов на человека: {event.movie_limit}",
        )


def reschedule_idle(event: Event) -> None:
    """Режим «после паузы»: каждый новый фильм сдвигает старт."""
    if event.kind == "wheel" and event.start_mode == "idle":
        event.spin_at = utcnow() + timedelta(minutes=event.idle_minutes)


def build_state(db: Session, event: Event, user: User) -> WheelState:
    now = utcnow()
    movies = get_movies(db, event.id)
    spins = get_spins(db, event.id)
    gone = eliminated_ids(event, spins, now)
    last = spins[-1] if spins else None

    countdown_to: datetime | None = None
    winner_id: int | None = None

    if last is not None:
        if now < last.started_at:
            phase = "countdown"
            countdown_to = last.started_at
        elif now < spin_end(last):
            phase = "spinning"
        elif event.wheel_mode == "classic":
            phase = "finished"
            winner_id = last.movie_id
        else:
            remaining = [m for m in movies if m.id not in gone]
            if len(remaining) == 1:
                phase = "finished"
                winner_id = remaining[0].id
            else:
                phase = "between"
    elif event.spin_at is not None and now < event.spin_at:
        phase = "countdown"
        countdown_to = event.spin_at
    else:
        phase = "collecting"

    is_owner = user.id == event.owner_id
    my_count = sum(1 for m in movies if m.added_by == user.id)
    limit = None if is_owner else event.movie_limit
    locked = is_locked(event, spins, now)

    return WheelState(
        server_time=aware(now),
        settings=WheelSettings(
            movie_limit=event.movie_limit,
            spin_seconds=event.spin_seconds,
            countdown_seconds=event.countdown_seconds,
            wheel_mode=event.wheel_mode,
            start_mode=event.start_mode,
            idle_minutes=event.idle_minutes,
        ),
        phase=phase,
        countdown_to=aware(countdown_to),
        spin_at=aware(event.spin_at),
        movies=[
            WheelMovie(
                id=m.id,
                title=m.title,
                genre=m.genre,
                poster_url=m.poster_url,
                added_by=m.added_by,
                eliminated=m.id in gone,
            )
            for m in movies
        ],
        spins=[
            WheelSpinOut(
                round_no=s.round_no,
                movie_id=s.movie_id,
                sectors=s.sectors,
                started_at=aware(s.started_at),
                duration_ms=s.duration_ms,
                turns=s.turns,
                sector_offset=s.sector_offset,
            )
            for s in spins
        ],
        winner_id=winner_id,
        locked=locked,
        can_add=(not locked) and (limit is None or my_count < limit),
        my_count=my_count,
        limit=limit,
    )